"""
Graph-Attention + Transformer multi-stock forecaster (model_type "lstm_gnn").

NOTE: despite the legacy name there is no LSTM; the temporal block is a
Transformer encoder. The name is kept so stored predictions/API stay compatible.

Design (scale-free, so stocks priced at 20 and 900 are comparable):
  * Inputs  : per-stock scale-free features (log return, RSI, MACD/close,
              volume change, 20d volatility, close/MA5 - 1), z-scored with a
              scaler fitted on the TRAINING rows only.
  * Targets : cumulative log return from the last observed close for each of the
              next H days (NOT absolute prices) -> price = last_close * exp(r).
  * Heads   : Normal(mean, std) on cumulative log return (NLL), plus realised
              |daily return| (MSE).
  * Validation is chronological with an H-day gap so overlapping target windows
    do not leak from train into validation. Best weights are restored.
  * Dropout is only active during training.
"""

import logging
import os
import pickle
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

import tensorflow as tf
from tensorflow.keras import layers, Model

log = logging.getLogger(__name__)
ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "./artifacts")

_HALF_LOG_2PI = 0.5 * float(np.log(2.0 * np.pi))


def _normal_nll(y, mean, std):
    """Mean negative log-likelihood of y under Normal(mean, std).
    Written out so we don't need tensorflow_probability."""
    z = (y - mean) / std
    return tf.reduce_mean(_HALF_LOG_2PI + tf.math.log(std) + 0.5 * tf.square(z))


# ── Feature engineering ────────────────────────────────────────────────────────

def _compute_features(df: pd.DataFrame) -> pd.DataFrame:
    close = df["close"].astype(float)
    volume = df["volume"].astype(float)

    out = pd.DataFrame(index=df.index)
    out["close"] = close

    # Log returns
    out["log_ret"] = np.log(close / close.shift(1))

    # RSI (14)
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    out["rsi"] = 100 - 100 / (1 + rs)

    # MACD
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    out["macd"] = (ema12 - ema26) / close          # scale-free

    # Volume change (stationary replacement for cumulative OBV)
    out["vol_chg"] = np.log1p(volume).diff().clip(-3, 3)

    # 20-day volatility
    out["volatility"] = out["log_ret"].rolling(20).std()

    # Distance from 5-day mean (scale-free trend signal)
    out["roll5"] = close / close.rolling(5).mean() - 1

    return out.dropna()


FEATURE_COLS = ["log_ret", "rsi", "macd", "vol_chg", "volatility", "roll5"]
TARGET_COL = "close"


# ── Graph Attention Layer (GAT) ───────────────────────────────────────────────

class GraphAttention(layers.Layer):
    """Single-head Graph Attention Layer with correct tiling for pairwise attention."""
    def __init__(self, units, activation='relu', use_bias=True, **kwargs):
        super().__init__(**kwargs)
        self.units = units
        self.activation = tf.keras.activations.get(activation)
        self.use_bias = use_bias
        self.w = None
        self.b = None
        self.a = None

    def build(self, input_shape):
        F = input_shape[-1]
        self.w = self.add_weight(shape=(F, self.units), initializer='glorot_uniform', name='w')
        self.a = self.add_weight(shape=(2 * self.units, 1), initializer='glorot_uniform', name='a')
        if self.use_bias:
            self.b = self.add_weight(shape=(self.units,), initializer='zeros', name='b')
        super().build(input_shape)

    def call(self, inputs):
        # inputs: (batch, nodes, features)
        h = tf.matmul(inputs, self.w)                     # (batch, nodes, units)

        # Expand dimensions for pairwise attention
        h_i = tf.expand_dims(h, axis=2)                   # (batch, nodes, 1, units)
        h_j = tf.expand_dims(h, axis=1)                   # (batch, 1, nodes, units)

        # Tile to make both (batch, nodes, nodes, units)
        nodes = tf.shape(h)[1]
        h_i_tiled = tf.tile(h_i, [1, 1, nodes, 1])        # (batch, nodes, nodes, units)
        h_j_tiled = tf.tile(h_j, [1, nodes, 1, 1])        # (batch, nodes, nodes, units)

        # Concatenate along feature dimension -> (batch, nodes, nodes, 2*units)
        concat_h = tf.concat([h_i_tiled, h_j_tiled], axis=-1)

        # Compute attention coefficients
        e = tf.matmul(concat_h, self.a)                   # (batch, nodes, nodes, 1)
        e = tf.squeeze(e, axis=-1)                        # (batch, nodes, nodes)
        e = tf.nn.leaky_relu(e, alpha=0.2)

        # Softmax over j
        alpha = tf.nn.softmax(e, axis=-1)                 # (batch, nodes, nodes)

        # Aggregation
        out = tf.matmul(alpha, h)                         # (batch, nodes, units)
        if self.use_bias:
            out = tf.nn.bias_add(out, self.b)
        return self.activation(out)

    def compute_output_shape(self, input_shape):
        return (input_shape[0], input_shape[1], self.units)

    def get_config(self):
        config = super().get_config()
        config.update({
            'units': self.units,
            'activation': tf.keras.activations.serialize(self.activation),
            'use_bias': self.use_bias,
        })
        return config


# ── Positional Encoding (FIXED: dtype handling) ───────────────────────────────

def positional_encoding(seq_len: int, d_model: int) -> tf.Tensor:
    """Sin/cos positional encoding (returns float32)."""
    positions = np.arange(seq_len)[:, np.newaxis]
    angles = positions / np.power(10000, (2 * (np.arange(d_model)[np.newaxis, :] // 2)) / d_model)
    pe = np.zeros((seq_len, d_model))
    pe[:, 0::2] = np.sin(angles[:, 0::2])
    pe[:, 1::2] = np.cos(angles[:, 1::2])
    return tf.cast(pe, dtype=tf.float32)


class AddPositionalEncoding(layers.Layer):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.pe = None

    def build(self, input_shape):
        seq_len = input_shape[1]
        d_model = input_shape[-1]
        # Generate float32 encoding, then cast to the layer's compute dtype (e.g., float16)
        pe = positional_encoding(seq_len, d_model)
        self.pe = tf.cast(pe, dtype=self.compute_dtype)
        super().build(input_shape)

    def call(self, inputs):
        # inputs already have the correct dtype
        return inputs + self.pe

    def compute_output_shape(self, input_shape):
        return input_shape


# ── Transformer Encoder Block ─────────────────────────────────────────────────

class TransformerBlock(layers.Layer):
    def __init__(self, embed_dim, num_heads, ff_dim, dropout_rate=0.1, **kwargs):
        super().__init__(**kwargs)
        self.embed_dim, self.num_heads, self.ff_dim, self.dropout_rate = embed_dim, num_heads, ff_dim, dropout_rate
        self.att = layers.MultiHeadAttention(num_heads=num_heads, key_dim=embed_dim)
        self.ffn = tf.keras.Sequential([
            layers.Dense(ff_dim, activation='relu'),
            layers.Dense(embed_dim)
        ])
        self.layernorm1 = layers.LayerNormalization(epsilon=1e-6)
        self.layernorm2 = layers.LayerNormalization(epsilon=1e-6)
        self.dropout1 = layers.Dropout(dropout_rate)
        self.dropout2 = layers.Dropout(dropout_rate)

    def call(self, inputs, training=False):
        attn_output = self.att(inputs, inputs)
        attn_output = self.dropout1(attn_output, training=training)
        out1 = self.layernorm1(inputs + attn_output)
        ffn_output = self.ffn(out1)
        ffn_output = self.dropout2(ffn_output, training=training)
        return self.layernorm2(out1 + ffn_output)

    def get_config(self):
        config = super().get_config()
        config.update({"embed_dim": self.embed_dim, "num_heads": self.num_heads,
                       "ff_dim": self.ff_dim, "dropout_rate": self.dropout_rate})
        return config


# ── Model Builder (distributional, no adjacency input) ─────────────────────────

def _build_modern_model(num_nodes: int, seq_len: int, num_features: int,
                        gat_units: int = 32,
                        transformer_embed_dim: int = 64,
                        num_heads: int = 4,
                        ff_dim: int = 128,
                        dropout_rate: float = 0.1,
                        forecast_horizon: int = 15):
    """
    Build a T-GAT + Transformer model with probabilistic output.
    Input: (batch, seq_len, num_nodes, num_features)
    Outputs:
        - price_mean, price_std (for Normal distribution)
        - volatility (point)
    """
    x_in = layers.Input(shape=(seq_len, num_nodes, num_features), name="x_in")

    # GAT at each timestep
    gat_layer = GraphAttention(gat_units, activation='relu')
    gat_out = layers.TimeDistributed(gat_layer, name="gat_timestep")(x_in)  # (batch, seq_len, nodes, gat_units)

    # Residual connection from raw input (projected)
    raw_proj = layers.TimeDistributed(layers.Dense(gat_units, use_bias=False), name="raw_proj")(x_in)
    gat_out = layers.Add()([gat_out, raw_proj])

    # Reshape for Transformer: (batch, seq_len, nodes*gat_units)
    gat_reshaped = layers.Reshape((seq_len, num_nodes * gat_units))(gat_out)

    # Positional encoding
    pos_enc = AddPositionalEncoding()(gat_reshaped)

    # Transformer encoder
    transformer = TransformerBlock(embed_dim=num_nodes * gat_units, num_heads=num_heads,
                                   ff_dim=ff_dim, dropout_rate=dropout_rate)
    transformer_out = transformer(pos_enc)  # (batch, seq_len, N*gat_units)

    # Pooling: take last timestep
    last_timestep = layers.Lambda(lambda x: x[:, -1, :], name="last_timestep")(transformer_out)

    # Price head (distributional)
    price_params = layers.Dense(2 * num_nodes * forecast_horizon, activation='linear', name="price_params")(last_timestep)
    price_reshaped = layers.Reshape((num_nodes, forecast_horizon, 2), name="price_reshaped")(price_params)
    price_mean = layers.Lambda(lambda x: x[..., 0], name="price_mean")(price_reshaped)
    price_std = layers.Lambda(lambda x: tf.nn.softplus(x[..., 1]) + 1e-6, name="price_std")(price_reshaped)

    # Volatility head
    vol_params = layers.Dense(num_nodes * forecast_horizon, activation='linear', name="vol_params")(last_timestep)
    vol_reshaped = layers.Reshape((num_nodes, forecast_horizon), name="vol_reshaped")(vol_params)
    vol_output = layers.Activation('softplus', name="volatility")(vol_reshaped)

    model = Model(inputs=x_in, outputs=[price_mean, price_std, vol_output])
    return model


# ── Main Model Class (Fully Fixed) ────────────────────────────────────────────

class LSTMGNNModel:
    """Multi-stock LSTM-GNN hybrid with modern upgrades."""

    MODEL_TYPE = "lstm_gnn"

    def __init__(self, tickers: List[str], seq_len: int = 30, forecast_horizon: int = 15,
                 gat_units: int = 32, transformer_embed_dim: int = 64,
                 num_heads: int = 4, ff_dim: int = 128, dropout_rate: float = 0.1):
        self.tickers = tickers
        self.seq_len = seq_len
        self.forecast_horizon = forecast_horizon
        self.gat_units = gat_units
        self.transformer_embed_dim = transformer_embed_dim
        self.num_heads = num_heads
        self.ff_dim = ff_dim
        self.dropout_rate = dropout_rate

        self.scaler = None                     # joint feature scaler (StandardScaler)
        self.keras_model = None
        self.feature_data: Dict[str, pd.DataFrame] = {}

    # ── Data preparation (joint normalisation, persistent scaler) ──────────────

    def _prepare_data(self, prices_by_ticker: Dict[str, pd.DataFrame], fit_scaler: bool = True,
                      fit_frac: float = 1.0) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """
        Compute features, align dates, apply joint z‑score normalisation.
        If fit_scaler is True, fit a new scaler; otherwise use stored self.scaler.
        Returns:
            node_arrays: (T, N, F) – scaled features
            close_targets: (T, N) – original close prices (for target)
            tickers: list of valid tickers
        """
        # Feature engineering per stock
        feat_dfs: Dict[str, pd.DataFrame] = {}
        for t, df in prices_by_ticker.items():
            if len(df) < self.seq_len + self.forecast_horizon + 30:
                log.warning("[LSTM-GNN] Skipping %s – too few rows (%d)", t, len(df))
                continue
            feat_dfs[t] = _compute_features(df)

        if len(feat_dfs) < 2:
            raise ValueError("[LSTM-GNN] Need at least 2 stocks with sufficient data.")

        tickers = list(feat_dfs.keys())
        self.tickers = tickers

        # Align dates
        common_idx = feat_dfs[tickers[0]].index
        for t in tickers[1:]:
            common_idx = common_idx.intersection(feat_dfs[t].index)
        common_idx = sorted(common_idx)
        self.last_common_date = common_idx[-1]
        log.info("[LSTM-GNN] Aligned on %d common dates, %d stocks", len(common_idx), len(tickers))

        # Stack features: (T, N, F)
        all_features = []
        for t in tickers:
            df_t = feat_dfs[t].loc[common_idx, FEATURE_COLS].values
            all_features.append(df_t)
        all_features = np.stack(all_features, axis=1)  # (T, N, F)

        T, N, F = all_features.shape

        # Joint normalisation
        if fit_scaler:
            # Fit on the earliest fit_frac of rows only (no look-ahead into validation)
            n_fit = max(2, int(T * fit_frac))
            self.scaler = StandardScaler()
            self.scaler.fit(all_features[:n_fit].reshape(-1, F))
            scaled_flat = self.scaler.transform(all_features.reshape(-1, F))
        else:
            if self.scaler is None:
                raise RuntimeError("[LSTM-GNN] No scaler available. Call fit() first.")
            flat_features = all_features.reshape(-1, F)
            scaled_flat = self.scaler.transform(flat_features)

        scaled_features = scaled_flat.reshape(T, N, F).astype(np.float32)

        # Collect close prices (original scale)
        close_targets = []
        for t in tickers:
            close_targets.append(feat_dfs[t].loc[common_idx, TARGET_COL].values[:, np.newaxis])  # (T, 1)
        close_targets = np.concatenate(close_targets, axis=1)  # (T, N)

        return scaled_features, close_targets, tickers

    # ── Build sequences ─────────────────────────────────────────────────────────

    def _make_sequences(self, features: np.ndarray, targets: np.ndarray):
        """
        features: (T, N, F)
        targets: (T, N) – close prices
        Returns:
            X: (S, seq_len, N, F)
            y_price: (S, N, horizon) – cumulative log return vs. last observed close
            y_vol: (S, N, horizon) – realised |daily log return|
        """
        T, N, F = features.shape
        X_list, y_price_list, y_vol_list = [], [], []

        # Compute log returns from close prices (daily)
        log_returns = np.diff(np.log(targets), axis=0)  # (T-1, N)

        for i in range(self.seq_len, T - self.forecast_horizon + 1):
            X_list.append(features[i - self.seq_len: i])

            # Target: cumulative log return from last observed close (index i-1)
            price_window = targets[i: i + self.forecast_horizon]  # (horizon, N)
            cum_ret = np.log(price_window / targets[i - 1])       # (horizon, N)
            y_price_list.append(cum_ret.T)                        # (N, horizon)

            # Volatility target: absolute daily log return of the forecast period
            # The return for day i (first forecast day) is log_returns[i-1]
            ret_window = log_returns[i-1: i-1 + self.forecast_horizon]  # (horizon, N)
            vol_target = np.abs(ret_window)                             # (horizon, N)
            y_vol_list.append(vol_target.T)                             # (N, horizon)

        X = np.array(X_list, dtype=np.float32)
        y_price = np.array(y_price_list, dtype=np.float32)
        y_vol = np.array(y_vol_list, dtype=np.float32)

        return X, y_price, y_vol

    # ── Fit (with NLL loss) ─────────────────────────────────────────────────────

    def fit(self, prices_by_ticker: Dict[str, pd.DataFrame],
            epochs: int = 50, batch_size: int = 32, validation_split: float = 0.1) -> None:
        """
        Train the model with NLL loss for price, MSE for volatility.
        """
        # Prepare data (fit scaler)
        scaled_features, close_targets, tickers = self._prepare_data(
            prices_by_ticker, fit_scaler=True, fit_frac=1.0 - validation_split)

        # Build sequences
        X, y_price, y_vol = self._make_sequences(scaled_features, close_targets)

        # Build model
        N = len(tickers)
        F = scaled_features.shape[2]
        self.keras_model = _build_modern_model(
            num_nodes=N,
            seq_len=self.seq_len,
            num_features=F,
            gat_units=self.gat_units,
            transformer_embed_dim=self.transformer_embed_dim,
            num_heads=self.num_heads,
            ff_dim=self.ff_dim,
            dropout_rate=self.dropout_rate,
            forecast_horizon=self.forecast_horizon,
        )

        # Learning rate schedule
        lr_schedule = tf.keras.optimizers.schedules.ExponentialDecay(
            initial_learning_rate=1e-3,
            decay_steps=1000,
            decay_rate=0.96,
            staircase=True
        )
        optimizer = tf.keras.optimizers.Adam(learning_rate=lr_schedule)

        # Prepare validation split
        # Chronological split with a horizon-sized gap: target windows overlap
        # H days, so without a gap validation targets leak into training.
        split = int((1 - validation_split) * X.shape[0])
        gap = self.forecast_horizon
        tr_end = max(1, split - gap)
        X_train, X_val = X[:tr_end], X[split:]
        y_price_train, y_price_val = y_price[:tr_end], y_price[split:]
        y_vol_train, y_vol_val = y_vol[:tr_end], y_vol[split:]
        if len(X_val) == 0:
            raise ValueError("[LSTM-GNN] Not enough data for a validation split.")
        self.val_baseline_nll = None

        # Custom training loop with gradient clipping
        @tf.function
        def train_step(x_batch, y_price_batch, y_vol_batch):
            with tf.GradientTape() as tape:
                price_mean, price_std, vol_pred = self.keras_model(x_batch, training=True)
                # Cast outputs to float32 for stable loss calculation
                price_mean = tf.cast(price_mean, tf.float32)
                price_std = tf.cast(price_std, tf.float32)
                vol_pred = tf.cast(vol_pred, tf.float32)
                y_price_batch = tf.cast(y_price_batch, tf.float32)
                y_vol_batch = tf.cast(y_vol_batch, tf.float32)

                nll = _normal_nll(y_price_batch, price_mean, price_std)
                vol_mse = tf.reduce_mean(tf.square(vol_pred - y_vol_batch))
                total_loss = nll + 0.1 * vol_mse

            grads = tape.gradient(total_loss, self.keras_model.trainable_variables)
            grads, _ = tf.clip_by_global_norm(grads, clip_norm=1.0)
            optimizer.apply_gradients(zip(grads, self.keras_model.trainable_variables))
            return total_loss, nll, vol_mse

        @tf.function
        def val_step(x_batch, y_price_batch, y_vol_batch):
            price_mean, price_std, vol_pred = self.keras_model(x_batch, training=False)
            price_mean = tf.cast(price_mean, tf.float32)
            price_std = tf.cast(price_std, tf.float32)
            vol_pred = tf.cast(vol_pred, tf.float32)
            y_price_batch = tf.cast(y_price_batch, tf.float32)
            y_vol_batch = tf.cast(y_vol_batch, tf.float32)

            nll = _normal_nll(y_price_batch, price_mean, price_std)
            vol_mse = tf.reduce_mean(tf.square(vol_pred - y_vol_batch))
            total_loss = nll + 0.1 * vol_mse
            return total_loss, nll, vol_mse

        # Training loop
        train_dataset = tf.data.Dataset.from_tensor_slices((X_train, y_price_train, y_vol_train)).batch(batch_size)
        val_dataset = tf.data.Dataset.from_tensor_slices((X_val, y_price_val, y_vol_val)).batch(batch_size)

        best_val_loss = float('inf')
        best_weights = None
        patience = 10
        patience_counter = 0

        for epoch in range(epochs):
            # Training
            epoch_loss = 0.0
            epoch_nll = 0.0
            epoch_vol_mse = 0.0
            n_batches = 0
            for xb, ypb, yvb in train_dataset:
                loss, nll, vol_mse = train_step(xb, ypb, yvb)
                epoch_loss += loss.numpy()
                epoch_nll += nll.numpy()
                epoch_vol_mse += vol_mse.numpy()
                n_batches += 1
            train_loss = epoch_loss / n_batches
            train_nll = epoch_nll / n_batches
            train_vol_mse = epoch_vol_mse / n_batches

            # Validation
            val_loss = 0.0
            val_nll = 0.0
            val_vol_mse = 0.0
            n_val = 0
            for xb, ypb, yvb in val_dataset:
                loss, nll, vol_mse = val_step(xb, ypb, yvb)
                val_loss += loss.numpy()
                val_nll += nll.numpy()
                val_vol_mse += vol_mse.numpy()
                n_val += 1
            val_loss /= n_val
            val_nll /= n_val
            val_vol_mse /= n_val

            log.info(f"Epoch {epoch+1}/{epochs} - loss: {train_loss:.4f} (nll: {train_nll:.4f}, vol: {train_vol_mse:.4f}) - val_loss: {val_loss:.4f} (nll: {val_nll:.4f}, vol: {val_vol_mse:.4f})")

            # Early stopping
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                patience_counter = 0
                best_weights = self.keras_model.get_weights()
            else:
                patience_counter += 1
                if patience_counter >= patience:
                    log.info("Early stopping triggered.")
                    break

        if best_weights is not None:
            self.keras_model.set_weights(best_weights)
        self.best_val_loss = best_val_loss
        log.info("[LSTM-GNN] Training complete (best val loss %.4f).", best_val_loss)

    # ── Prediction (with distributional output) ─────────────────────────────────

    def predict_all(self, prices_by_ticker: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """
        Returns {ticker: DataFrame(target_date, predicted_close, lower_bound, upper_bound, predicted_volatility)}
        """
        if self.keras_model is None:
            raise RuntimeError("[LSTM-GNN] Not trained. Call fit() first.")

        # Prepare data using the stored scaler
        scaled_features, close_targets, tickers = self._prepare_data(prices_by_ticker, fit_scaler=False)
        T, N, F = scaled_features.shape
        if T < self.seq_len:
            raise ValueError("[LSTM-GNN] Not enough aligned data for prediction.")

        # Get last window
        window = scaled_features[-self.seq_len:]  # (seq_len, N, F)
        X_pred = window[np.newaxis, :, :, :]       # (1, seq_len, N, F)

        # Predict
        price_mean, price_std, vol = self.keras_model.predict(X_pred, verbose=0)
        price_mean = price_mean[0]  # (N, horizon)
        price_std = price_std[0]    # (N, horizon)
        vol = vol[0]                # (N, horizon)

        # Build results
        results = {}
        last_date = pd.Timestamp(self.last_common_date).date()
        dates = pd.bdate_range(start=last_date + pd.Timedelta(days=1), periods=self.forecast_horizon).date

        for i, t in enumerate(tickers):
            last_close = float(close_targets[-1, i])
            # Model outputs cumulative log returns -> convert to price levels
            pred_prices = last_close * np.exp(price_mean[i])
            pred_vol = vol[i]
            lower = last_close * np.exp(price_mean[i] - 1.96 * price_std[i])  # 95% CI
            upper = last_close * np.exp(price_mean[i] + 1.96 * price_std[i])
            results[t] = pd.DataFrame({
                "target_date": dates,
                "predicted_close": pred_prices,
                "predicted_volatility": pred_vol,
                "lower_bound": lower,
                "upper_bound": upper,
            })
        return results

    # ── Persistence ─────────────────────────────────────────────────────────────

    # Only the WEIGHTS are saved. Full-model .keras files can't be reloaded
    # because Keras 3 cannot infer the output shapes of the Lambda layers;
    # instead load() rebuilds the same architecture from the saved metadata
    # and loads the weights into it.
    WEIGHTS_FILE = "lstm_gnn.weights.h5"
    META_FILE = "lstm_gnn_meta.pkl"

    def save(self) -> None:
        os.makedirs(ARTIFACTS_DIR, exist_ok=True)
        if self.keras_model:
            self.keras_model.save_weights(os.path.join(ARTIFACTS_DIR, self.WEIGHTS_FILE))
        with open(os.path.join(ARTIFACTS_DIR, self.META_FILE), "wb") as f:
            pickle.dump({
                "tickers": self.tickers,
                "scaler": self.scaler,
                "seq_len": self.seq_len,
                "forecast_horizon": self.forecast_horizon,
                "num_features": len(FEATURE_COLS),
                "gat_units": self.gat_units,
                "transformer_embed_dim": self.transformer_embed_dim,
                "num_heads": self.num_heads,
                "ff_dim": self.ff_dim,
                "dropout_rate": self.dropout_rate,
                "last_common_date": getattr(self, "last_common_date", None),
            }, f)

    def load(self) -> bool:
        weights_path = os.path.join(ARTIFACTS_DIR, self.WEIGHTS_FILE)
        meta_path = os.path.join(ARTIFACTS_DIR, self.META_FILE)
        if not (os.path.exists(weights_path) and os.path.exists(meta_path)):
            return False

        with open(meta_path, "rb") as f:
            meta = pickle.load(f)

        self.tickers = meta["tickers"]
        self.scaler = meta["scaler"]
        self.seq_len = meta["seq_len"]
        self.forecast_horizon = meta["forecast_horizon"]
        self.gat_units = meta["gat_units"]
        self.transformer_embed_dim = meta["transformer_embed_dim"]
        self.num_heads = meta["num_heads"]
        self.ff_dim = meta["ff_dim"]
        self.dropout_rate = meta["dropout_rate"]
        self.last_common_date = meta.get("last_common_date")

        self.keras_model = _build_modern_model(
            num_nodes=len(self.tickers),
            seq_len=self.seq_len,
            num_features=meta.get("num_features", len(FEATURE_COLS)),
            gat_units=self.gat_units,
            transformer_embed_dim=self.transformer_embed_dim,
            num_heads=self.num_heads,
            ff_dim=self.ff_dim,
            dropout_rate=self.dropout_rate,
            forecast_horizon=self.forecast_horizon,
        )
        self.keras_model.load_weights(weights_path)
        return True
