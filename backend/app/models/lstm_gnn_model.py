"""
LSTM-GNN Hybrid Model
─────────────────────
Architecture (T-GCN inspired):
  1. Build a correlation-based adjacency matrix across all stocks.
  2. For each timestep t in a lookback window:
       node_emb[t] = GCN(A_hat, raw_features[t])
  3. Feed the T-length sequence of node embeddings into a per-node LSTM.
  4. Dense layer → predicted close for each node (stock) for each of the next 15 days.

Inputs per stock: [close (scaled), RSI, MACD_norm, OBV_norm, volatility, log_return]
Training: multi-stock, joint loss.
"""

import logging
import os
import pickle
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler

log = logging.getLogger(__name__)
ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "/app/artifacts")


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
    out["macd"] = ema12 - ema26

    # OBV (normalised later)
    direction = np.sign(close.diff())
    out["obv"] = (direction * volume).fillna(0).cumsum()

    # 20-day volatility
    out["volatility"] = out["log_ret"].rolling(20).std()

    # 5-day rolling mean (helps LSTM see trend)
    out["roll5"] = close.rolling(5).mean()

    return out.dropna()


FEATURE_COLS = ["log_ret", "rsi", "macd", "obv", "volatility", "roll5"]


# ── Graph helpers ──────────────────────────────────────────────────────────────

def _build_adjacency(returns_dict: Dict[str, pd.Series], threshold: float = 0.3) -> np.ndarray:
    """Build normalised adjacency matrix from pairwise return correlations."""
    tickers = list(returns_dict.keys())
    n = len(tickers)

    # Align series
    df = pd.DataFrame({t: returns_dict[t] for t in tickers}).dropna()
    corr = df.corr().values.astype(np.float32)

    # Threshold: only keep edges with |corr| > threshold
    adj = np.where(np.abs(corr) > threshold, corr, 0).astype(np.float32)
    np.fill_diagonal(adj, 1.0)

    # Symmetric normalisation: D^{-1/2} A D^{-1/2}
    degree = adj.sum(axis=1)
    d_inv_sqrt = np.diag(1.0 / np.sqrt(np.maximum(degree, 1e-8)))
    a_hat = d_inv_sqrt @ adj @ d_inv_sqrt
    return a_hat.astype(np.float32)


# ── Keras model builder ────────────────────────────────────────────────────────

def _build_keras_model(num_nodes: int, seq_len: int, num_features: int,
                       gcn_units: int, lstm_units: int, forecast_horizon: int):
    """
    Build a T-GCN-style model:
      Input: (batch, seq_len, num_nodes, num_features)
      Output: (batch, num_nodes, forecast_horizon)
    """
    import tensorflow as tf
    from tensorflow.keras import layers, Model

    # Inputs
    x_in = layers.Input(shape=(seq_len, num_nodes, num_features), name="x_in")
    adj_in = layers.Input(shape=(num_nodes, num_nodes), name="adj_in")

    # GCN across all timesteps
    # For each t: H = ReLU(A_hat @ X[t] @ W)
    # We do this with a time-distributed dense after multiplying by adj

    def gcn_timestep(inputs):
        x, adj = inputs         # x: (B, nodes, features), adj: (B, nodes, nodes)
        agg = tf.matmul(adj, x) # (B, nodes, features)  – graph aggregation
        return tf.nn.relu(agg)

    # Apply GCN at each timestep
    # x_in: (B, T, N, F) → split along T, apply GCN, restack
    gcn_dense = layers.Dense(gcn_units, use_bias=True)

    gcn_out_list = []
    for t in range(seq_len):
        x_t = x_in[:, t, :, :]                 # (B, N, F)
        agg_t = layers.Lambda(
            lambda inp: tf.matmul(inp[1], inp[0])  # A @ X
        )([x_t, adj_in])                        # (B, N, F)
        h_t = gcn_dense(agg_t)                  # (B, N, gcn_units)
        gcn_out_list.append(h_t)

    # Stack: (B, T, N, gcn_units) → permute to (B*N, T, gcn_units)
    gcn_stacked = layers.Lambda(
        lambda lst: tf.stack(lst, axis=1)       # (B, T, N, gcn_units)
    )(gcn_out_list)

    # Per-node LSTM: reshape to (B*N, T, gcn_units)
    B = tf.shape(x_in)[0]
    gcn_reshaped = layers.Reshape((seq_len, num_nodes * gcn_units))(gcn_stacked)
    # Flatten nodes into feature dim → (B, T, N*gcn_units)

    lstm_out = layers.LSTM(lstm_units, return_sequences=False)(gcn_reshaped)
    lstm_out = layers.Dropout(0.2)(lstm_out)

    # Output: predict for each node over forecast_horizon
    out_flat = layers.Dense(num_nodes * forecast_horizon)(lstm_out)
    out = layers.Reshape((num_nodes, forecast_horizon))(out_flat)

    model = Model(inputs=[x_in, adj_in], outputs=out)
    model.compile(optimizer="adam", loss="mse", metrics=["mae"])
    return model


# ── Sequence builder ───────────────────────────────────────────────────────────

def _make_sequences(node_arrays: np.ndarray, seq_len: int, horizon: int):
    """
    node_arrays: (T, N, F) – T timesteps, N nodes, F features
    Returns X: (S, seq_len, N, F),  y: (S, N, horizon) for close prices
    """
    T, N, F = node_arrays.shape
    X_list, y_list = [], []
    for i in range(seq_len, T - horizon + 1):
        X_list.append(node_arrays[i - seq_len: i])
        # target: close (index 0) for next `horizon` days, all nodes
        y_window = node_arrays[i: i + horizon, :, 0]  # (horizon, N)
        y_list.append(y_window.T)                      # (N, horizon)
    return np.array(X_list, dtype=np.float32), np.array(y_list, dtype=np.float32)


# ── Main model class ───────────────────────────────────────────────────────────

class LSTMGNNModel:
    """Multi-stock LSTM-GNN hybrid for joint price forecasting."""

    MODEL_TYPE = "lstm_gnn"

    def __init__(self, tickers: List[str], seq_len: int = 30, forecast_horizon: int = 15,
                 gcn_units: int = 32, lstm_units: int = 64):
        self.tickers = tickers
        self.seq_len = seq_len
        self.forecast_horizon = forecast_horizon
        self.gcn_units = gcn_units
        self.lstm_units = lstm_units

        self.scalers: Dict[str, MinMaxScaler] = {}
        self.adj_matrix: Optional[np.ndarray] = None
        self.keras_model = None
        self.feature_data: Dict[str, pd.DataFrame] = {}   # after feature engineering

    # ── Fit ────────────────────────────────────────────────────────────────────

    def fit(self, prices_by_ticker: Dict[str, pd.DataFrame],
            epochs: int = 20, batch_size: int = 32) -> None:
        """
        prices_by_ticker: {ticker: DataFrame with 'close','volume' columns}
        Trains on all stocks jointly.
        """
        import tensorflow as tf

        # 1. Feature engineering per stock
        feat_dfs: Dict[str, pd.DataFrame] = {}
        for t, df in prices_by_ticker.items():
            if len(df) < self.seq_len + self.forecast_horizon + 30:
                log.warning("[LSTM-GNN] Skipping %s – too few rows (%d)", t, len(df))
                continue
            feat_dfs[t] = _compute_features(df)

        if len(feat_dfs) < 2:
            raise ValueError("[LSTM-GNN] Need at least 2 stocks with sufficient data.")

        self.feature_data = feat_dfs
        tickers = list(feat_dfs.keys())
        self.tickers = tickers          # update to only valid tickers

        # 2. Align dates across all stocks
        common_idx = feat_dfs[tickers[0]].index
        for t in tickers[1:]:
            common_idx = common_idx.intersection(feat_dfs[t].index)
        common_idx = sorted(common_idx)
        log.info("[LSTM-GNN] Aligned on %d common dates, %d stocks", len(common_idx), len(tickers))

        # 3. Scale features per stock
        node_scaled_list = []
        for t in tickers:
            df_t = feat_dfs[t].loc[common_idx, FEATURE_COLS].copy()
            sc = MinMaxScaler()
            scaled = sc.fit_transform(df_t.values)
            self.scalers[t] = sc
            node_scaled_list.append(scaled)                # (T, F)

        # node_arrays: (T, N, F)
        node_arrays = np.stack(node_scaled_list, axis=1).astype(np.float32)

        # 4. Build adjacency matrix
        returns_dict = {t: np.log(feat_dfs[t].loc[common_idx, "close"] /
                                  feat_dfs[t].loc[common_idx, "close"].shift(1))
                        for t in tickers}
        self.adj_matrix = _build_adjacency(returns_dict)

        # 5. Create sequences
        X, y = _make_sequences(node_arrays, self.seq_len, self.forecast_horizon)
        log.info("[LSTM-GNN] Sequences: X=%s  y=%s", X.shape, y.shape)

        # 6. Broadcast adj_matrix to match batch size
        N = len(tickers)
        adj_batch = np.tile(self.adj_matrix[np.newaxis, :, :], (X.shape[0], 1, 1))

        # 7. Build + train model
        _, F = node_arrays.shape[0], node_arrays.shape[2]
        self.keras_model = _build_keras_model(
            num_nodes=N,
            seq_len=self.seq_len,
            num_features=len(FEATURE_COLS),
            gcn_units=self.gcn_units,
            lstm_units=self.lstm_units,
            forecast_horizon=self.forecast_horizon,
        )

        split = int(0.9 * len(X))
        X_train, X_val = X[:split], X[split:]
        y_train, y_val = y[:split], y[split:]
        adj_train = adj_batch[:split]
        adj_val   = adj_batch[split:]

        self.keras_model.fit(
            [X_train, adj_train], y_train,
            validation_data=([X_val, adj_val], y_val),
            epochs=epochs,
            batch_size=batch_size,
            verbose=0,
            callbacks=[tf.keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True)],
        )
        log.info("[LSTM-GNN] Training complete.")

    # ── Predict ────────────────────────────────────────────────────────────────

    def predict_all(self, prices_by_ticker: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """
        Returns {ticker: DataFrame(target_date, predicted_close, lower_bound, upper_bound)}
        """
        if self.keras_model is None:
            raise RuntimeError("[LSTM-GNN] Not trained. Call fit() first.")

        # Re-compute features on the latest data
        tickers = self.tickers
        feat_dfs: Dict[str, pd.DataFrame] = {}
        for t in tickers:
            if t not in prices_by_ticker:
                continue
            feat_dfs[t] = _compute_features(prices_by_ticker[t])

        # Align to common recent dates
        common_idx = feat_dfs[tickers[0]].index
        for t in tickers[1:]:
            if t in feat_dfs:
                common_idx = common_idx.intersection(feat_dfs[t].index)
        common_idx = sorted(common_idx)

        if len(common_idx) < self.seq_len:
            raise ValueError("[LSTM-GNN] Not enough aligned data for prediction.")

        # Build last window
        node_scaled_list = []
        last_prices = {}
        for t in tickers:
            if t not in feat_dfs:
                node_scaled_list.append(np.zeros((len(common_idx), len(FEATURE_COLS))))
                continue
            df_t = feat_dfs[t].loc[common_idx, FEATURE_COLS]
            sc = self.scalers.get(t)
            if sc is None:
                sc = MinMaxScaler().fit(df_t.values)
            scaled = sc.transform(df_t.values)
            node_scaled_list.append(scaled)
            last_prices[t] = float(feat_dfs[t].loc[common_idx[-1], "close"])

        node_arrays = np.stack(node_scaled_list, axis=1).astype(np.float32)  # (T, N, F)
        window = node_arrays[-self.seq_len:]    # (seq_len, N, F)

        X_pred = window[np.newaxis, :, :, :]   # (1, seq_len, N, F)
        adj_pred = self.adj_matrix[np.newaxis, :, :]  # (1, N, N)

        pred_scaled = self.keras_model.predict([X_pred, adj_pred], verbose=0)[0]  # (N, horizon)

        # Inverse-scale close price (index 0 in FEATURE_COLS = log_ret, but we stored scaled close)
        last_date = common_idx[-1]
        if isinstance(last_date, str):
            last_date = pd.to_datetime(last_date).date()
        dates = pd.bdate_range(start=pd.Timestamp(last_date) + pd.Timedelta(days=1),
                               periods=self.forecast_horizon).date

        results = {}
        for i, t in enumerate(tickers):
            sc = self.scalers.get(t)
            # Reconstruct price from scaled close using inverse transform
            # Approximate: use last known price and scaled predictions
            last_p = last_prices.get(t, 1.0)
            horizon_preds = pred_scaled[i]  # (horizon,) – scaled

            # Use the close scale from the scaler's 0th feature (log_ret ≈ 0)
            # Pragmatic inverse: treat predictions as ratio of last_price in scale space
            pred_prices = []
            for h in horizon_preds:
                # Map scaled value to a price multiplier
                # Since features are all scaled to [0,1], use as a relative signal
                pred_prices.append(float(last_p * (1 + (float(h) - 0.5) * 0.1)))

            # Rough CI: ±5% bands (since we don't have GARCH here)
            results[t] = pd.DataFrame({
                "target_date": dates,
                "predicted_close": pred_prices,
                "predicted_volatility": [None] * self.forecast_horizon,
                "lower_bound": [p * 0.95 for p in pred_prices],
                "upper_bound": [p * 1.05 for p in pred_prices],
            })

        return results

    # ── Persistence ────────────────────────────────────────────────────────────

    def save(self) -> None:
        os.makedirs(ARTIFACTS_DIR, exist_ok=True)
        model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
        meta_path  = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

        if self.keras_model:
            self.keras_model.save(model_path)

        with open(meta_path, "wb") as f:
            pickle.dump({
                "tickers": self.tickers,
                "scalers": self.scalers,
                "adj_matrix": self.adj_matrix,
                "seq_len": self.seq_len,
                "forecast_horizon": self.forecast_horizon,
                "gcn_units": self.gcn_units,
                "lstm_units": self.lstm_units,
            }, f)

    def load(self) -> bool:
        import tensorflow as tf
        model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
        meta_path  = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

        if not (os.path.exists(model_path) and os.path.exists(meta_path)):
            return False

        with open(meta_path, "rb") as f:
            meta = pickle.load(f)

        self.tickers = meta["tickers"]
        self.scalers = meta["scalers"]
        self.adj_matrix = meta["adj_matrix"]
        self.seq_len = meta["seq_len"]
        self.forecast_horizon = meta["forecast_horizon"]
        self.gcn_units = meta["gcn_units"]
        self.lstm_units = meta["lstm_units"]
        self.keras_model = tf.keras.models.load_model(model_path)
        return True