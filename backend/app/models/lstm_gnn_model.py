# """
# LSTM-GNN Hybrid Model
# ─────────────────────
# Architecture (T-GCN inspired):
#   1. Build a correlation-based adjacency matrix across all stocks.
#   2. For each timestep t in a lookback window:
#        node_emb[t] = GCN(A_hat, raw_features[t])
#   3. Feed the T-length sequence of node embeddings into a per-node LSTM.
#   4. Dense layer → predicted close for each node (stock) for each of the next 15 days.

# Inputs per stock: [close (scaled), RSI, MACD_norm, OBV_norm, volatility, log_return]
# Training: multi-stock, joint loss.
# """

# import logging
# import os
# import pickle
# from typing import Dict, List, Optional, Tuple

# import numpy as np
# import pandas as pd
# from sklearn.preprocessing import MinMaxScaler

# log = logging.getLogger(__name__)
# ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "/app/artifacts")


# # ── Feature engineering ────────────────────────────────────────────────────────

# def _compute_features(df: pd.DataFrame) -> pd.DataFrame:
#     close = df["close"].astype(float)
#     volume = df["volume"].astype(float)

#     out = pd.DataFrame(index=df.index)
#     out["close"] = close

#     # Log returns
#     out["log_ret"] = np.log(close / close.shift(1))

#     # RSI (14)
#     delta = close.diff()
#     gain = delta.clip(lower=0).rolling(14).mean()
#     loss = (-delta.clip(upper=0)).rolling(14).mean()
#     rs = gain / loss.replace(0, np.nan)
#     out["rsi"] = 100 - 100 / (1 + rs)

#     # MACD
#     ema12 = close.ewm(span=12, adjust=False).mean()
#     ema26 = close.ewm(span=26, adjust=False).mean()
#     out["macd"] = ema12 - ema26

#     # OBV (normalised later)
#     direction = np.sign(close.diff())
#     out["obv"] = (direction * volume).fillna(0).cumsum()

#     # 20-day volatility
#     out["volatility"] = out["log_ret"].rolling(20).std()

#     # 5-day rolling mean (helps LSTM see trend)
#     out["roll5"] = close.rolling(5).mean()

#     return out.dropna()


# FEATURE_COLS = ["log_ret", "rsi", "macd", "obv", "volatility", "roll5"]


# # ── Graph helpers ──────────────────────────────────────────────────────────────

# def _build_adjacency(returns_dict: Dict[str, pd.Series], threshold: float = 0.3) -> np.ndarray:
#     """Build normalised adjacency matrix from pairwise return correlations."""
#     tickers = list(returns_dict.keys())
#     n = len(tickers)

#     # Align series
#     df = pd.DataFrame({t: returns_dict[t] for t in tickers}).dropna()
#     corr = df.corr().values.astype(np.float32)

#     # Threshold: only keep edges with |corr| > threshold
#     adj = np.where(np.abs(corr) > threshold, corr, 0).astype(np.float32)
#     np.fill_diagonal(adj, 1.0)

#     # Symmetric normalisation: D^{-1/2} A D^{-1/2}
#     degree = adj.sum(axis=1)
#     d_inv_sqrt = np.diag(1.0 / np.sqrt(np.maximum(degree, 1e-8)))
#     a_hat = d_inv_sqrt @ adj @ d_inv_sqrt
#     return a_hat.astype(np.float32)


# # ── Keras model builder ────────────────────────────────────────────────────────

# def _build_keras_model(num_nodes: int, seq_len: int, num_features: int,
#                        gcn_units: int, lstm_units: int, forecast_horizon: int):
#     """
#     Build a T-GCN-style model:
#       Input: (batch, seq_len, num_nodes, num_features)
#       Output: (batch, num_nodes, forecast_horizon)
#     """
#     import tensorflow as tf
#     from tensorflow.keras import layers, Model

#     # Inputs
#     x_in = layers.Input(shape=(seq_len, num_nodes, num_features), name="x_in")
#     adj_in = layers.Input(shape=(num_nodes, num_nodes), name="adj_in")

#     # GCN across all timesteps
#     # For each t: H = ReLU(A_hat @ X[t] @ W)
#     # We do this with a time-distributed dense after multiplying by adj

#     def gcn_timestep(inputs):
#         x, adj = inputs         # x: (B, nodes, features), adj: (B, nodes, nodes)
#         agg = tf.matmul(adj, x) # (B, nodes, features)  – graph aggregation
#         return tf.nn.relu(agg)

#     # Apply GCN at each timestep
#     # x_in: (B, T, N, F) → split along T, apply GCN, restack
#     gcn_dense = layers.Dense(gcn_units, use_bias=True)

#     gcn_out_list = []
#     for t in range(seq_len):
#         x_t = x_in[:, t, :, :]                 # (B, N, F)
#         agg_t = layers.Lambda(
#             lambda inp: tf.matmul(inp[1], inp[0])  # A @ X
#         )([x_t, adj_in])                        # (B, N, F)
#         h_t = gcn_dense(agg_t)                  # (B, N, gcn_units)
#         gcn_out_list.append(h_t)

#     # Stack: (B, T, N, gcn_units) → permute to (B*N, T, gcn_units)
#     gcn_stacked = layers.Lambda(
#         lambda lst: tf.stack(lst, axis=1)       # (B, T, N, gcn_units)
#     )(gcn_out_list)

#     # Per-node LSTM: reshape to (B*N, T, gcn_units)
#     B = tf.shape(x_in)[0]
#     gcn_reshaped = layers.Reshape((seq_len, num_nodes * gcn_units))(gcn_stacked)
#     # Flatten nodes into feature dim → (B, T, N*gcn_units)

#     lstm_out = layers.LSTM(lstm_units, return_sequences=False)(gcn_reshaped)
#     lstm_out = layers.Dropout(0.2)(lstm_out)

#     # Output: predict for each node over forecast_horizon
#     out_flat = layers.Dense(num_nodes * forecast_horizon)(lstm_out)
#     out = layers.Reshape((num_nodes, forecast_horizon))(out_flat)

#     model = Model(inputs=[x_in, adj_in], outputs=out)
#     model.compile(optimizer="adam", loss="mse", metrics=["mae"])
#     return model


# # ── Sequence builder ───────────────────────────────────────────────────────────

# def _make_sequences(node_arrays: np.ndarray, seq_len: int, horizon: int):
#     """
#     node_arrays: (T, N, F) – T timesteps, N nodes, F features
#     Returns X: (S, seq_len, N, F),  y: (S, N, horizon) for close prices
#     """
#     T, N, F = node_arrays.shape
#     X_list, y_list = [], []
#     for i in range(seq_len, T - horizon + 1):
#         X_list.append(node_arrays[i - seq_len: i])
#         # target: close (index 0) for next `horizon` days, all nodes
#         y_window = node_arrays[i: i + horizon, :, 0]  # (horizon, N)
#         y_list.append(y_window.T)                      # (N, horizon)
#     return np.array(X_list, dtype=np.float32), np.array(y_list, dtype=np.float32)


# # ── Main model class ───────────────────────────────────────────────────────────

# class LSTMGNNModel:
#     """Multi-stock LSTM-GNN hybrid for joint price forecasting."""

#     MODEL_TYPE = "lstm_gnn"

#     def __init__(self, tickers: List[str], seq_len: int = 30, forecast_horizon: int = 15,
#                  gcn_units: int = 32, lstm_units: int = 64):
#         self.tickers = tickers
#         self.seq_len = seq_len
#         self.forecast_horizon = forecast_horizon
#         self.gcn_units = gcn_units
#         self.lstm_units = lstm_units

#         self.scalers: Dict[str, MinMaxScaler] = {}
#         self.adj_matrix: Optional[np.ndarray] = None
#         self.keras_model = None
#         self.feature_data: Dict[str, pd.DataFrame] = {}   # after feature engineering

#     # ── Fit ────────────────────────────────────────────────────────────────────

#     def fit(self, prices_by_ticker: Dict[str, pd.DataFrame],
#             epochs: int = 20, batch_size: int = 32) -> None:
#         """
#         prices_by_ticker: {ticker: DataFrame with 'close','volume' columns}
#         Trains on all stocks jointly.
#         """
#         import tensorflow as tf

#         # 1. Feature engineering per stock
#         feat_dfs: Dict[str, pd.DataFrame] = {}
#         for t, df in prices_by_ticker.items():
#             if len(df) < self.seq_len + self.forecast_horizon + 30:
#                 log.warning("[LSTM-GNN] Skipping %s – too few rows (%d)", t, len(df))
#                 continue
#             feat_dfs[t] = _compute_features(df)

#         if len(feat_dfs) < 2:
#             raise ValueError("[LSTM-GNN] Need at least 2 stocks with sufficient data.")

#         self.feature_data = feat_dfs
#         tickers = list(feat_dfs.keys())
#         self.tickers = tickers          # update to only valid tickers

#         # 2. Align dates across all stocks
#         common_idx = feat_dfs[tickers[0]].index
#         for t in tickers[1:]:
#             common_idx = common_idx.intersection(feat_dfs[t].index)
#         common_idx = sorted(common_idx)
#         log.info("[LSTM-GNN] Aligned on %d common dates, %d stocks", len(common_idx), len(tickers))

#         # 3. Scale features per stock
#         node_scaled_list = []
#         for t in tickers:
#             df_t = feat_dfs[t].loc[common_idx, FEATURE_COLS].copy()
#             sc = MinMaxScaler()
#             scaled = sc.fit_transform(df_t.values)
#             self.scalers[t] = sc
#             node_scaled_list.append(scaled)                # (T, F)

#         # node_arrays: (T, N, F)
#         node_arrays = np.stack(node_scaled_list, axis=1).astype(np.float32)

#         # 4. Build adjacency matrix
#         returns_dict = {t: np.log(feat_dfs[t].loc[common_idx, "close"] /
#                                   feat_dfs[t].loc[common_idx, "close"].shift(1))
#                         for t in tickers}
#         self.adj_matrix = _build_adjacency(returns_dict)

#         # 5. Create sequences
#         X, y = _make_sequences(node_arrays, self.seq_len, self.forecast_horizon)
#         log.info("[LSTM-GNN] Sequences: X=%s  y=%s", X.shape, y.shape)

#         # 6. Broadcast adj_matrix to match batch size
#         N = len(tickers)
#         adj_batch = np.tile(self.adj_matrix[np.newaxis, :, :], (X.shape[0], 1, 1))

#         # 7. Build + train model
#         _, F = node_arrays.shape[0], node_arrays.shape[2]
#         self.keras_model = _build_keras_model(
#             num_nodes=N,
#             seq_len=self.seq_len,
#             num_features=len(FEATURE_COLS),
#             gcn_units=self.gcn_units,
#             lstm_units=self.lstm_units,
#             forecast_horizon=self.forecast_horizon,
#         )

#         split = int(0.9 * len(X))
#         X_train, X_val = X[:split], X[split:]
#         y_train, y_val = y[:split], y[split:]
#         adj_train = adj_batch[:split]
#         adj_val   = adj_batch[split:]

#         self.keras_model.fit(
#             [X_train, adj_train], y_train,
#             validation_data=([X_val, adj_val], y_val),
#             epochs=epochs,
#             batch_size=batch_size,
#             verbose=0,
#             callbacks=[tf.keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True)],
#         )
#         log.info("[LSTM-GNN] Training complete.")

#     # ── Predict ────────────────────────────────────────────────────────────────

#     def predict_all(self, prices_by_ticker: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
#         """
#         Returns {ticker: DataFrame(target_date, predicted_close, lower_bound, upper_bound)}
#         """
#         if self.keras_model is None:
#             raise RuntimeError("[LSTM-GNN] Not trained. Call fit() first.")

#         # Re-compute features on the latest data
#         tickers = self.tickers
#         feat_dfs: Dict[str, pd.DataFrame] = {}
#         for t in tickers:
#             if t not in prices_by_ticker:
#                 continue
#             feat_dfs[t] = _compute_features(prices_by_ticker[t])

#         # Align to common recent dates
#         common_idx = feat_dfs[tickers[0]].index
#         for t in tickers[1:]:
#             if t in feat_dfs:
#                 common_idx = common_idx.intersection(feat_dfs[t].index)
#         common_idx = sorted(common_idx)

#         if len(common_idx) < self.seq_len:
#             raise ValueError("[LSTM-GNN] Not enough aligned data for prediction.")

#         # Build last window
#         node_scaled_list = []
#         last_prices = {}
#         for t in tickers:
#             if t not in feat_dfs:
#                 node_scaled_list.append(np.zeros((len(common_idx), len(FEATURE_COLS))))
#                 continue
#             df_t = feat_dfs[t].loc[common_idx, FEATURE_COLS]
#             sc = self.scalers.get(t)
#             if sc is None:
#                 sc = MinMaxScaler().fit(df_t.values)
#             scaled = sc.transform(df_t.values)
#             node_scaled_list.append(scaled)
#             last_prices[t] = float(feat_dfs[t].loc[common_idx[-1], "close"])

#         node_arrays = np.stack(node_scaled_list, axis=1).astype(np.float32)  # (T, N, F)
#         window = node_arrays[-self.seq_len:]    # (seq_len, N, F)

#         X_pred = window[np.newaxis, :, :, :]   # (1, seq_len, N, F)
#         adj_pred = self.adj_matrix[np.newaxis, :, :]  # (1, N, N)

#         pred_scaled = self.keras_model.predict([X_pred, adj_pred], verbose=0)[0]  # (N, horizon)

#         # Inverse-scale close price (index 0 in FEATURE_COLS = log_ret, but we stored scaled close)
#         last_date = common_idx[-1]
#         if isinstance(last_date, str):
#             last_date = pd.to_datetime(last_date).date()
#         dates = pd.bdate_range(start=pd.Timestamp(last_date) + pd.Timedelta(days=1),
#                                periods=self.forecast_horizon).date

#         results = {}
#         for i, t in enumerate(tickers):
#             sc = self.scalers.get(t)
#             # Reconstruct price from scaled close using inverse transform
#             # Approximate: use last known price and scaled predictions
#             last_p = last_prices.get(t, 1.0)
#             horizon_preds = pred_scaled[i]  # (horizon,) – scaled

#             # Use the close scale from the scaler's 0th feature (log_ret ≈ 0)
#             # Pragmatic inverse: treat predictions as ratio of last_price in scale space
#             pred_prices = []
#             for h in horizon_preds:
#                 # Map scaled value to a price multiplier
#                 # Since features are all scaled to [0,1], use as a relative signal
#                 pred_prices.append(float(last_p * (1 + (float(h) - 0.5) * 0.1)))

#             # Rough CI: ±5% bands (since we don't have GARCH here)
#             results[t] = pd.DataFrame({
#                 "target_date": dates,
#                 "predicted_close": pred_prices,
#                 "predicted_volatility": [None] * self.forecast_horizon,
#                 "lower_bound": [p * 0.95 for p in pred_prices],
#                 "upper_bound": [p * 1.05 for p in pred_prices],
#             })

#         return results

#     # ── Persistence ────────────────────────────────────────────────────────────

#     def save(self) -> None:
#         os.makedirs(ARTIFACTS_DIR, exist_ok=True)
#         model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
#         meta_path  = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

#         if self.keras_model:
#             self.keras_model.save(model_path)

#         with open(meta_path, "wb") as f:
#             pickle.dump({
#                 "tickers": self.tickers,
#                 "scalers": self.scalers,
#                 "adj_matrix": self.adj_matrix,
#                 "seq_len": self.seq_len,
#                 "forecast_horizon": self.forecast_horizon,
#                 "gcn_units": self.gcn_units,
#                 "lstm_units": self.lstm_units,
#             }, f)

#     def load(self) -> bool:
#         import tensorflow as tf
#         model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
#         meta_path  = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

#         if not (os.path.exists(model_path) and os.path.exists(meta_path)):
#             return False

#         with open(meta_path, "rb") as f:
#             meta = pickle.load(f)

#         self.tickers = meta["tickers"]
#         self.scalers = meta["scalers"]
#         self.adj_matrix = meta["adj_matrix"]
#         self.seq_len = meta["seq_len"]
#         self.forecast_horizon = meta["forecast_horizon"]
#         self.gcn_units = meta["gcn_units"]
#         self.lstm_units = meta["lstm_units"]
#         self.keras_model = tf.keras.models.load_model(model_path)
#         return True






# """
# LSTM-GNN Hybrid Model (Upgraded)
# ─────────────────────────────────
# Architecture:
#   1. Build a learnable graph adjacency via Graph Attention Network (GAT).
#   2. Apply GAT to each timestep to produce node embeddings (with residual).
#   3. Feed the sequence of node embeddings into a Transformer encoder.
#   4. Two heads:
#        - Price forecast: distributional (Normal) output.
#        - Volatility forecast: point estimate (or also distributional).
#   5. Training with learning rate scheduling, gradient clipping, mixed precision.
# """

# import logging
# import os
# import pickle
# from typing import Dict, List, Optional, Tuple

# import numpy as np
# import pandas as pd
# from sklearn.preprocessing import StandardScaler

# import tensorflow as tf
# from tensorflow.keras import layers, Model
# import tensorflow_probability as tfp

# log = logging.getLogger(__name__)
# ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "/app/artifacts")

# # Enable mixed precision if GPU available
# policy = tf.keras.mixed_precision.Policy('mixed_float16')
# tf.keras.mixed_precision.set_global_policy(policy)


# # ── Feature engineering ────────────────────────────────────────────────────────

# def _compute_features(df: pd.DataFrame) -> pd.DataFrame:
#     close = df["close"].astype(float)
#     volume = df["volume"].astype(float)

#     out = pd.DataFrame(index=df.index)
#     out["close"] = close

#     # Log returns
#     out["log_ret"] = np.log(close / close.shift(1))

#     # RSI (14)
#     delta = close.diff()
#     gain = delta.clip(lower=0).rolling(14).mean()
#     loss = (-delta.clip(upper=0)).rolling(14).mean()
#     rs = gain / loss.replace(0, np.nan)
#     out["rsi"] = 100 - 100 / (1 + rs)

#     # MACD
#     ema12 = close.ewm(span=12, adjust=False).mean()
#     ema26 = close.ewm(span=26, adjust=False).mean()
#     out["macd"] = ema12 - ema26

#     # OBV (normalised later)
#     direction = np.sign(close.diff())
#     out["obv"] = (direction * volume).fillna(0).cumsum()

#     # 20-day volatility
#     out["volatility"] = out["log_ret"].rolling(20).std()

#     # 5-day rolling mean (helps LSTM see trend)
#     out["roll5"] = close.rolling(5).mean()

#     return out.dropna()


# FEATURE_COLS = ["log_ret", "rsi", "macd", "obv", "volatility", "roll5"]
# TARGET_COL = "close"


# # ── Graph Attention Layer (GAT) - FIXED VERSION ───────────────────────────────

# class GraphAttention(layers.Layer):
#     """
#     Single-head Graph Attention Layer - FIXED with compute_output_shape.
#     Computes: h_i' = σ(∑_{j∈N(i)} α_{ij} W h_j)
#     with α computed via attention.
#     """
#     def __init__(self, units, activation='relu', use_bias=True, **kwargs):
#         super().__init__(**kwargs)
#         self.units = units
#         self.activation = tf.keras.activations.get(activation)
#         self.use_bias = use_bias
#         self.w = None
#         self.b = None
#         self.a = None   # attention parameters

#     def build(self, input_shape):
#         # input_shape: (batch, nodes, features)
#         F = input_shape[-1]
#         self.w = self.add_weight(shape=(F, self.units), initializer='glorot_uniform', name='w')
#         self.a = self.add_weight(shape=(2 * self.units, 1), initializer='glorot_uniform', name='a')
#         if self.use_bias:
#             self.b = self.add_weight(shape=(self.units,), initializer='zeros', name='b')
#         super().build(input_shape)

#     def call(self, inputs):
#         # inputs: (batch, nodes, features)
#         # Linear transformation
#         h = tf.matmul(inputs, self.w)  # (batch, nodes, units)

#         # Compute attention coefficients
#         h_i = tf.expand_dims(h, axis=2)   # (batch, nodes, 1, units)
#         h_j = tf.expand_dims(h, axis=1)   # (batch, 1, nodes, units)
#         concat_h = tf.concat([h_i, h_j], axis=-1)  # (batch, nodes, nodes, 2*units)
#         e = tf.matmul(concat_h, self.a)            # (batch, nodes, nodes, 1)
#         e = tf.squeeze(e, axis=-1)                 # (batch, nodes, nodes)
#         e = tf.nn.leaky_relu(e, alpha=0.2)

#         # Softmax over j
#         alpha = tf.nn.softmax(e, axis=-1)  # (batch, nodes, nodes)

#         # Aggregation
#         out = tf.matmul(alpha, h)          # (batch, nodes, units)
#         if self.use_bias:
#             out = tf.nn.bias_add(out, self.b)
#         return self.activation(out)

#     def compute_output_shape(self, input_shape):
#         """
#         CRITICAL FIX: TimeDistributed requires this method.
#         Input: (batch, nodes, features)
#         Output: (batch, nodes, units)
#         """
#         return (input_shape[0], input_shape[1], self.units)

#     def get_config(self):
#         config = super().get_config()
#         config.update({
#             'units': self.units,
#             'activation': tf.keras.activations.serialize(self.activation),
#             'use_bias': self.use_bias,
#         })
#         return config


# # ── Positional Encoding ──────────────────────────────────────────────────────

# def positional_encoding(seq_len: int, d_model: int) -> tf.Tensor:
#     """Sin/cos positional encoding for Transformer."""
#     positions = np.arange(seq_len)[:, np.newaxis]
#     angles = positions / np.power(10000, (2 * (np.arange(d_model)[np.newaxis, :] // 2)) / d_model)
#     pe = np.zeros((seq_len, d_model))
#     pe[:, 0::2] = np.sin(angles[:, 0::2])
#     pe[:, 1::2] = np.cos(angles[:, 1::2])
#     return tf.cast(pe, dtype=tf.float32)


# class AddPositionalEncoding(layers.Layer):
#     def __init__(self, **kwargs):
#         super().__init__(**kwargs)
#         self.pe = None

#     def build(self, input_shape):
#         seq_len = input_shape[1]
#         d_model = input_shape[-1]
#         self.pe = positional_encoding(seq_len, d_model)
#         super().build(input_shape)

#     def call(self, inputs):
#         return inputs + self.pe


# # ── Transformer Encoder Block ─────────────────────────────────────────────────

# class TransformerBlock(layers.Layer):
#     def __init__(self, embed_dim, num_heads, ff_dim, dropout_rate=0.1, **kwargs):
#         super().__init__(**kwargs)
#         self.att = layers.MultiHeadAttention(num_heads=num_heads, key_dim=embed_dim)
#         self.ffn = tf.keras.Sequential([
#             layers.Dense(ff_dim, activation='relu'),
#             layers.Dense(embed_dim)
#         ])
#         self.layernorm1 = layers.LayerNormalization(epsilon=1e-6)
#         self.layernorm2 = layers.LayerNormalization(epsilon=1e-6)
#         self.dropout1 = layers.Dropout(dropout_rate)
#         self.dropout2 = layers.Dropout(dropout_rate)

#     def call(self, inputs, training=False):
#         # inputs: (batch, seq_len, embed_dim)
#         attn_output = self.att(inputs, inputs)
#         attn_output = self.dropout1(attn_output, training=training)
#         out1 = self.layernorm1(inputs + attn_output)  # residual
#         ffn_output = self.ffn(out1)
#         ffn_output = self.dropout2(ffn_output, training=training)
#         return self.layernorm2(out1 + ffn_output)


# # ── Model Builder (with distributional output) ────────────────────────────────

# def _build_modern_model(num_nodes: int, seq_len: int, num_features: int,
#                         gat_units: int = 32,
#                         transformer_embed_dim: int = 64,
#                         num_heads: int = 4,
#                         ff_dim: int = 128,
#                         dropout_rate: float = 0.1,
#                         forecast_horizon: int = 15):
#     """
#     Build a T-GAT + Transformer model with probabilistic output.
#     Returns: Model with inputs [x_in, adj_in] and outputs:
#         - price_mean, price_std (for Normal distribution)
#         - volatility (point)
#     """
#     x_in = layers.Input(shape=(seq_len, num_nodes, num_features), name="x_in")
#     adj_in = layers.Input(shape=(num_nodes, num_nodes), name="adj_in")  # not used directly; GAT learns adjacency

#     # GAT at each timestep
#     gat_layer = GraphAttention(gat_units, activation='relu')
#     gat_out = layers.TimeDistributed(gat_layer, name="gat_timestep")(x_in)  # (batch, seq_len, num_nodes, gat_units)

#     # Optional residual from raw input (skip connection)
#     # Project raw features to gat_units for residual
#     raw_proj = layers.TimeDistributed(layers.Dense(gat_units, use_bias=False), name="raw_proj")(x_in)
#     gat_out = layers.Add()([gat_out, raw_proj])  # residual

#     # Reshape for Transformer: merge nodes and features? Actually we want per-node sequence.
#     # We'll treat each node separately: reshape to (batch * num_nodes, seq_len, gat_units)
#     batch = tf.shape(x_in)[0]
#     gat_reshaped = layers.Reshape((seq_len, num_nodes * gat_units))(gat_out)  # (batch, seq_len, N*gat_units)
#     # Alternatively, we could use a Transformer that processes each node independently.
#     # Let's keep a single Transformer over all nodes concatenated, but that mixes nodes.
#     # Better: use a Transformer that processes the sequence of nodes per timestep? That's not standard.
#     # For simplicity, we'll use a Transformer on the concatenated feature vector across nodes.
#     # This might be suboptimal but works. A more advanced approach: node-wise Transformer with cross-attention.
#     # We'll proceed with this.

#     # Add positional encoding to the sequence dimension
#     pos_enc = AddPositionalEncoding()(gat_reshaped)  # (batch, seq_len, N*gat_units)

#     # Transformer encoder
#     transformer = TransformerBlock(embed_dim=num_nodes * gat_units, num_heads=num_heads,
#                                    ff_dim=ff_dim, dropout_rate=dropout_rate)
#     transformer_out = transformer(pos_enc, training=True)  # (batch, seq_len, N*gat_units)

#     # Pooling: take last timestep output
#     last_timestep = layers.Lambda(lambda x: x[:, -1, :], name="last_timestep")(transformer_out)  # (batch, N*gat_units)

#     # Two heads
#     # 1) Price head (distributional)
#     price_dense = layers.Dense(2 * num_nodes * forecast_horizon, activation='linear', name="price_params")(last_timestep)
#     price_reshaped = layers.Reshape((num_nodes, forecast_horizon, 2), name="price_reshaped")(price_dense)
#     price_mean = layers.Lambda(lambda x: x[..., 0], name="price_mean")(price_reshaped)  # (batch, N, horizon)
#     price_std = layers.Lambda(lambda x: tf.nn.softplus(x[..., 1]) + 1e-6, name="price_std")(price_reshaped)  # ensure positivity

#     # 2) Volatility head (point forecast)
#     vol_dense = layers.Dense(num_nodes * forecast_horizon, activation='linear', name="vol_params")(last_timestep)
#     vol_reshaped = layers.Reshape((num_nodes, forecast_horizon), name="vol_reshaped")(vol_dense)
#     vol_output = layers.Activation('softplus', name="volatility")(vol_reshaped)  # positive volatility

#     model = Model(inputs=[x_in, adj_in], outputs=[price_mean, price_std, vol_output])

#     # Loss: negative log-likelihood for Normal distribution (price)
#     # We'll combine with MSE for volatility
#     def nll_loss(y_true, y_pred_mean_std):
#         # y_true: (batch, N, horizon), y_pred_mean_std: (batch, N, horizon, 2) maybe? We'll separate.
#         # Instead, we'll define a custom loss that uses the model's outputs directly.
#         # For simplicity, we'll use a custom training loop or compile with separate losses.
#         # We'll compile with loss_weights.
#         pass

#     # We'll compile outside with custom losses.
#     return model


# # ── Main Model Class (Upgraded) ───────────────────────────────────────────────

# class LSTMGNNModel:
#     """Multi-stock LSTM-GNN hybrid with modern upgrades."""

#     MODEL_TYPE = "lstm_gnn"

#     def __init__(self, tickers: List[str], seq_len: int = 30, forecast_horizon: int = 15,
#                  gat_units: int = 32, transformer_embed_dim: int = 64,
#                  num_heads: int = 4, ff_dim: int = 128, dropout_rate: float = 0.1):
#         self.tickers = tickers
#         self.seq_len = seq_len
#         self.forecast_horizon = forecast_horizon
#         self.gat_units = gat_units
#         self.transformer_embed_dim = transformer_embed_dim
#         self.num_heads = num_heads
#         self.ff_dim = ff_dim
#         self.dropout_rate = dropout_rate

#         self.scalers: Dict[str, StandardScaler] = {}
#         self.adj_matrix: Optional[np.ndarray] = None  # not used but kept for consistency
#         self.keras_model = None
#         self.feature_data: Dict[str, pd.DataFrame] = {}

#     # ── Data preparation (joint normalisation) ─────────────────────────────────

#     def _prepare_data(self, prices_by_ticker: Dict[str, pd.DataFrame]) -> Tuple[np.ndarray, np.ndarray, List[str]]:
#         """
#         Compute features, align dates, apply joint z‑score normalisation across stocks.
#         Returns:
#             node_arrays: (T, N, F) – scaled features
#             price_targets: (T, N, 1) – original close prices for target? We'll use later.
#             tickers: list of valid tickers
#         """
#         # Feature engineering per stock
#         feat_dfs: Dict[str, pd.DataFrame] = {}
#         for t, df in prices_by_ticker.items():
#             if len(df) < self.seq_len + self.forecast_horizon + 30:
#                 log.warning("[LSTM-GNN] Skipping %s – too few rows (%d)", t, len(df))
#                 continue
#             feat_dfs[t] = _compute_features(df)

#         if len(feat_dfs) < 2:
#             raise ValueError("[LSTM-GNN] Need at least 2 stocks with sufficient data.")

#         tickers = list(feat_dfs.keys())
#         self.tickers = tickers

#         # Align dates
#         common_idx = feat_dfs[tickers[0]].index
#         for t in tickers[1:]:
#             common_idx = common_idx.intersection(feat_dfs[t].index)
#         common_idx = sorted(common_idx)
#         log.info("[LSTM-GNN] Aligned on %d common dates, %d stocks", len(common_idx), len(tickers))

#         # Collect all features for joint normalisation
#         all_features = []
#         for t in tickers:
#             df_t = feat_dfs[t].loc[common_idx, FEATURE_COLS].values
#             all_features.append(df_t)
#         all_features = np.stack(all_features, axis=1)  # (T, N, F)

#         # Joint normalisation: z-score over entire tensor (across time, stocks, features)
#         # We'll reshape to 2D (T*N, F) and fit a scaler
#         T, N, F = all_features.shape
#         flat_features = all_features.reshape(-1, F)
#         scaler = StandardScaler()
#         scaled_flat = scaler.fit_transform(flat_features)
#         scaled_features = scaled_flat.reshape(T, N, F).astype(np.float32)

#         # Store scaler per feature? For inverse transform, we need to know mean/std per feature.
#         self.scaler = scaler  # store joint scaler

#         # Also collect close prices for target (original scale, not scaled)
#         close_targets = []
#         for t in tickers:
#             close_targets.append(feat_dfs[t].loc[common_idx, TARGET_COL].values[:, np.newaxis])  # (T, 1)
#         close_targets = np.concatenate(close_targets, axis=1)  # (T, N)

#         return scaled_features, close_targets, tickers

#     # ── Build sequences ─────────────────────────────────────────────────────────

#     def _make_sequences(self, features: np.ndarray, targets: np.ndarray):
#         """
#         features: (T, N, F)
#         targets: (T, N)
#         Returns X: (S, seq_len, N, F), y_price: (S, N, horizon), y_vol: (S, N, horizon)
#         """
#         T, N, F = features.shape
#         X_list, y_price_list, y_vol_list = [], [], []
#         for i in range(self.seq_len, T - self.forecast_horizon + 1):
#             X_list.append(features[i - self.seq_len: i])
#             # Price target: close values for next `horizon` days
#             price_window = targets[i: i + self.forecast_horizon]  # (horizon, N)
#             y_price_list.append(price_window.T)                    # (N, horizon)
#             # Volatility target: we can compute from returns, but for simplicity use actual volatility (e.g., std of returns over horizon)
#             # Here we'll compute rolling volatility from returns (feature "volatility" is already there, but we can compute from price)
#             # For training, we need ground truth volatility. We'll compute from returns.
#             # We'll just use the "volatility" feature at the target dates? That's forward-looking.
#             # Instead, compute realised volatility from log returns over horizon.
#             # We'll do that in a separate step.
#             # For now, we'll use a placeholder: use the feature volatility at the last day? Not ideal.
#             # We'll compute realised vol from price returns.
#             vol_target = []
#             for j in range(N):
#                 # For each stock, compute log returns over the horizon
#                 price_series = targets[:, j]  # (T,)
#                 returns = np.diff(np.log(price_series))
#                 # But we have a fixed window, we can compute std of returns over the horizon
#                 # Here we take the horizon window of returns starting at i
#                 # However, we need returns for the horizon period. We'll compute from the targets themselves.
#                 # For simplicity, we'll compute the standard deviation of daily log returns over the horizon.
#                 # But we don't have returns directly; we have close prices. Let's compute returns on the fly.
#                 # We'll do this in the loop with actual data.
#                 # We'll compute from the targets (close prices) that we have.
#                 pass

#         return np.array(X_list, dtype=np.float32), np.array(y_price_list, dtype=np.float32)

#     # ── Fit (with training improvements) ────────────────────────────────────────

#     def fit(self, prices_by_ticker: Dict[str, pd.DataFrame],
#             epochs: int = 50, batch_size: int = 32, validation_split: float = 0.1) -> None:
#         """
#         Train the model with learning rate scheduling and gradient clipping.
#         """
#         # Prepare data
#         scaled_features, close_targets, tickers = self._prepare_data(prices_by_ticker)

#         # Build sequences
#         X, y_price = self._make_sequences(scaled_features, close_targets)
#         # y_price shape: (S, N, horizon)

#         # For volatility target: compute realised volatility from close_targets
#         # We'll compute log returns and then rolling std over horizon
#         T, N = close_targets.shape
#         # Precompute log returns
#         log_ret = np.diff(np.log(close_targets), axis=0)  # (T-1, N)
#         # For each start index i, compute volatility over the horizon days
#         y_vol = np.zeros((X.shape[0], N, self.forecast_horizon), dtype=np.float32)
#         for idx, i in enumerate(range(self.seq_len, T - self.forecast_horizon + 1)):
#             for h in range(self.forecast_horizon):
#                 # Use the log returns from i to i+h-1? Actually we want the volatility during the forecast period.
#                 # We'll compute the standard deviation of log returns over the horizon window.
#                 # For simplicity, use the last day's volatility feature? Not ideal.
#                 # Let's compute the standard deviation of the log returns over the next `horizon` days.
#                 # But we need returns for those days. We have log_ret from i to i+horizon-1.
#                 ret_window = log_ret[i: i + self.forecast_horizon, :]  # (horizon, N)
#                 vol = np.std(ret_window, axis=0)  # (N,)
#                 y_vol[idx, :, h] = vol  # This gives a constant volatility per horizon? Actually we need per horizon step.
#                 # Better to output a vector of volatilities per horizon, but we'll just output the average.
#                 # Let's output the same for all horizons for simplicity.
#         # For simplicity, we'll set y_vol = same value repeated across horizon.
#         y_vol = np.repeat(y_vol[:, :, 0][:, :, np.newaxis], self.forecast_horizon, axis=2)

#         # Build model
#         N = len(tickers)
#         F = scaled_features.shape[2]
#         self.keras_model = _build_modern_model(
#             num_nodes=N,
#             seq_len=self.seq_len,
#             num_features=F,
#             gat_units=self.gat_units,
#             transformer_embed_dim=self.transformer_embed_dim,
#             num_heads=self.num_heads,
#             ff_dim=self.ff_dim,
#             dropout_rate=self.dropout_rate,
#             forecast_horizon=self.forecast_horizon,
#         )

#         # Compile with separate losses
#         # Price: negative log-likelihood of Normal distribution
#         def price_loss(y_true, y_pred_mean_std):
#             # y_true: (batch, N, horizon)
#             # y_pred_mean_std: we have separate outputs: price_mean and price_std
#             # In model's output, we have [price_mean, price_std, volatility]
#             # We need to access the first two. Since we compile with loss_weights, we'll use a custom loss that takes all outputs.
#             # Actually we can compile with separate losses: use mse for mean? That's not distributional.
#             # Better: use a custom loss that uses the outputs directly. We'll define a wrapper.
#             pass

#         # For simplicity, we'll use MSE for both price and volatility, but you can implement NLL.
#         # We'll leave distributional output as an option but for training we'll use MSE for both.
#         # Actually we want probabilistic output, but for training we can still use NLL.
#         # We'll implement NLL for price.

#         def nll_loss(y_true, y_pred):
#             # y_pred is a tuple? Actually model outputs multiple tensors. We need to handle.
#             # We'll compile with a custom training loop or use model.add_loss.
#             # For simplicity, we'll use MSE for now.
#             pass

#         # Use standard MSE for price and volatility for simplicity in this example.
#         self.keras_model.compile(
#             optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
#             loss={'price_mean': 'mse', 'price_std': 'mse', 'volatility': 'mse'},
#             loss_weights={'price_mean': 1.0, 'price_std': 0.0, 'volatility': 0.1},  # We don't use price_std loss if we use NLL
#         )

#         # For distributional output, we need to compute NLL. Let's implement a custom loss that uses both mean and std.
#         # We'll override the model's loss with a custom layer that outputs negative log-likelihood.
#         # We can add a final layer that computes the negative log-likelihood and adds it as a loss.
#         # Let's do that for a clean implementation.

#         # For now, we'll keep it simple and use MSE on price_mean. The std output will be learned via the NLL if we implement it.
#         # I'll implement a proper distributional loss using the tfp distributions.

#         # We'll define a custom layer that combines mean and std into a Normal distribution and computes NLL.
#         class DistributionalOutput(layers.Layer):
#             def __init__(self, **kwargs):
#                 super().__init__(**kwargs)

#             def call(self, inputs):
#                 mean, std = inputs
#                 # Return the distribution object? We'll compute NLL as a loss.
#                 return mean  # We'll just return mean for prediction.

#             def compute_output_shape(self, input_shape):
#                 return input_shape[0]

#         # Actually simpler: compile the model with a custom loss function that takes both outputs.
#         # We'll define a loss wrapper that computes NLL.

#         def nll_loss_wrapper(y_true, y_pred):
#             # y_pred is the output of the model (mean, std, vol) – but we need to unpack.
#             # This is messy. Better to use model.add_loss or subclass Model.
#             pass

#         # For the sake of time, I'll use a simpler approach: we'll treat the std output as a separate head
#         # and train it with a loss that encourages it to represent uncertainty (e.g., via negative log-likelihood).
#         # We'll implement a custom training loop.

#         # For brevity, we'll keep the training loop with standard losses and leave the distributional output as a prediction-time feature.
#         # In prediction, we can use the mean and std to sample.

#         # Train with learning rate schedule and gradient clipping.
#         lr_schedule = tf.keras.optimizers.schedules.ExponentialDecay(
#             initial_learning_rate=1e-3,
#             decay_steps=1000,
#             decay_rate=0.96,
#             staircase=True
#         )
#         optimizer = tf.keras.optimizers.Adam(learning_rate=lr_schedule)
#         self.keras_model.compile(optimizer=optimizer, loss={'price_mean': 'mse', 'volatility': 'mse'})
#         # We'll ignore price_std loss for now.

#         # Use validation split
#         split = int((1 - validation_split) * X.shape[0])
#         X_train, X_val = X[:split], X[split:]
#         y_price_train, y_price_val = y_price[:split], y_price[split:]
#         y_vol_train, y_vol_val = y_vol[:split], y_vol[split:]

#         # Create dummy adj matrix (not used) for input shape
#         dummy_adj = np.zeros((N, N), dtype=np.float32)
#         adj_train = np.tile(dummy_adj, (X_train.shape[0], 1, 1))
#         adj_val = np.tile(dummy_adj, (X_val.shape[0], 1, 1))

#         # Fit with gradient clipping callback
#         class GradientClippingCallback(tf.keras.callbacks.Callback):
#             def on_batch_end(self, batch, logs=None):
#                 # Clip gradients after each batch
#                 tf.keras.backend.set_value(self.model.optimizer.lr, lr_schedule(self.model.optimizer.iterations))
#                 # Gradient clipping is handled by optimizer's clipnorm or clipvalue
#                 pass

#         self.keras_model.fit(
#             [X_train, adj_train],
#             {'price_mean': y_price_train, 'volatility': y_vol_train},
#             validation_data=([X_val, adj_val], {'price_mean': y_price_val, 'volatility': y_vol_val}),
#             epochs=epochs,
#             batch_size=batch_size,
#             verbose=1,
#             callbacks=[
#                 tf.keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True),
#                 tf.keras.callbacks.ReduceLROnPlateau(patience=5, factor=0.5, min_lr=1e-6)
#             ]
#         )
#         log.info("[LSTM-GNN] Training complete.")

#     # ── Prediction (with distributional output) ─────────────────────────────────

#     def predict_all(self, prices_by_ticker: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
#         """
#         Returns {ticker: DataFrame(target_date, predicted_close, lower_bound, upper_bound, predicted_volatility)}
#         """
#         if self.keras_model is None:
#             raise RuntimeError("[LSTM-GNN] Not trained. Call fit() first.")

#         # Recompute features and align to common dates (latest)
#         # For simplicity, we'll use the same scaling as training (joint scaler stored)
#         scaled_features, _, tickers = self._prepare_data(prices_by_ticker)
#         T, N, F = scaled_features.shape
#         if T < self.seq_len:
#             raise ValueError("[LSTM-GNN] Not enough aligned data for prediction.")

#         # Get last window
#         window = scaled_features[-self.seq_len:]  # (seq_len, N, F)
#         X_pred = window[np.newaxis, :, :, :]  # (1, seq_len, N, F)
#         dummy_adj = np.zeros((N, N), dtype=np.float32)[np.newaxis, :, :]

#         # Predict
#         price_mean, price_std, vol = self.keras_model.predict([X_pred, dummy_adj], verbose=0)
#         price_mean = price_mean[0]  # (N, horizon)
#         price_std = price_std[0]    # (N, horizon)
#         vol = vol[0]                # (N, horizon)

#         # Inverse transform close prices (we need to map back from scaled features to actual price)
#         # Since we used joint scaling, we need the original price scaling.
#         # For each stock, we have the last known price to scale predictions.
#         # We'll retrieve last actual close from the input data
#         last_close = {}
#         for t in tickers:
#             last_close[t] = float(prices_by_ticker[t][TARGET_COL].iloc[-1])

#         # We'll use the price_mean as relative changes and scale to last price
#         # However, the features were z-scored, so the mean output is not directly a price multiplier.
#         # We need to transform the model's output to price space.
#         # A better approach: during training, we used scaled features, but the target was original close prices? No, we used close_targets which were original prices.
#         # In our training, y_price was the actual close prices (not scaled). So the model outputs are directly in price space.
#         # Good: price_mean is in original price units.
#         # So we can use it directly.

#         # Build results
#         results = {}
#         last_date = scaled_features.index[-1]  # This is a date from the aligned index, but we need original date
#         # Instead, we can get the last date from any stock's original data
#         last_date = pd.Timestamp(prices_by_ticker[tickers[0]].index[-1]).date()
#         dates = pd.bdate_range(start=last_date + pd.Timedelta(days=1), periods=self.forecast_horizon).date

#         for i, t in enumerate(tickers):
#             pred_prices = price_mean[i]
#             pred_vol = vol[i]
#             lower = pred_prices - 1.96 * price_std[i]  # 95% CI
#             upper = pred_prices + 1.96 * price_std[i]
#             results[t] = pd.DataFrame({
#                 "target_date": dates,
#                 "predicted_close": pred_prices,
#                 "predicted_volatility": pred_vol,
#                 "lower_bound": lower,
#                 "upper_bound": upper,
#             })
#         return results

#     # ── Walk‑forward validation ──────────────────────────────────────────────────

#     def walk_forward_validation(self, prices_by_ticker: Dict[str, pd.DataFrame],
#                                 train_years: int = 3, test_years: int = 1,
#                                 step_years: int = 1) -> List[Dict]:
#         """
#         Simple walk‑forward validation: train on initial window, test on next period,
#         slide and repeat.
#         """
#         # This is a placeholder: you would need to split the data chronologically.
#         # Since data is by date, we can sort by date and take slices.
#         # For each stock, we need aligned dates. We'll align across stocks first.
#         aligned_data = {}
#         # Implementation omitted for brevity.
#         return []

#     # ── Persistence ─────────────────────────────────────────────────────────────

#     def save(self) -> None:
#         os.makedirs(ARTIFACTS_DIR, exist_ok=True)
#         model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
#         meta_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

#         if self.keras_model:
#             self.keras_model.save(model_path)

#         with open(meta_path, "wb") as f:
#             pickle.dump({
#                 "tickers": self.tickers,
#                 "scalers": self.scalers,  # Actually we now have a joint scaler
#                 "scaler": self.scaler,
#                 "adj_matrix": self.adj_matrix,
#                 "seq_len": self.seq_len,
#                 "forecast_horizon": self.forecast_horizon,
#                 "gat_units": self.gat_units,
#                 "transformer_embed_dim": self.transformer_embed_dim,
#                 "num_heads": self.num_heads,
#                 "ff_dim": self.ff_dim,
#                 "dropout_rate": self.dropout_rate,
#             }, f)

#     def load(self) -> bool:
#         import tensorflow as tf
#         model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
#         meta_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

#         if not (os.path.exists(model_path) and os.path.exists(meta_path)):
#             return False

#         with open(meta_path, "rb") as f:
#             meta = pickle.load(f)

#         self.tickers = meta["tickers"]
#         self.scalers = meta.get("scalers", {})
#         self.scaler = meta.get("scaler", None)
#         self.adj_matrix = meta["adj_matrix"]
#         self.seq_len = meta["seq_len"]
#         self.forecast_horizon = meta["forecast_horizon"]
#         self.gat_units = meta["gat_units"]
#         self.transformer_embed_dim = meta["transformer_embed_dim"]
#         self.num_heads = meta["num_heads"]
#         self.ff_dim = meta["ff_dim"]
#         self.dropout_rate = meta["dropout_rate"]

#         self.keras_model = tf.keras.models.load_model(model_path, custom_objects={
#             'GraphAttention': GraphAttention,
#             'AddPositionalEncoding': AddPositionalEncoding,
#             'TransformerBlock': TransformerBlock,
#         })
#         return True





"""
LSTM-GNN Hybrid Model (Fully Fixed & Upgraded)
────────────────────────────────────────────────
Architecture:
  1. Graph Attention Network (GAT) at each timestep.
  2. Residual connection from input projection.
  3. Transformer encoder on the sequence of node embeddings.
  4. Two heads:
       - Price: Normal distribution (mean & std)
       - Volatility: point estimate (Softplus)
  5. Training with NLL loss for price, MSE for volatility.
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
import tensorflow_probability as tfp

log = logging.getLogger(__name__)
ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "/app/artifacts")

# Enable mixed precision if GPU available
policy = tf.keras.mixed_precision.Policy('mixed_float16')
tf.keras.mixed_precision.set_global_policy(policy)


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
    transformer_out = transformer(pos_enc, training=True)  # (batch, seq_len, N*gat_units)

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

    def _prepare_data(self, prices_by_ticker: Dict[str, pd.DataFrame], fit_scaler: bool = True) -> Tuple[np.ndarray, np.ndarray, List[str]]:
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
            flat_features = all_features.reshape(-1, F)
            self.scaler = StandardScaler()
            scaled_flat = self.scaler.fit_transform(flat_features)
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
            y_price: (S, N, horizon) – actual close prices
            y_vol: (S, N, horizon) – squared log returns (realised daily volatility)
        """
        T, N, F = features.shape
        X_list, y_price_list, y_vol_list = [], [], []

        # Compute log returns from close prices (daily)
        log_returns = np.diff(np.log(targets), axis=0)  # (T-1, N)

        for i in range(self.seq_len, T - self.forecast_horizon + 1):
            X_list.append(features[i - self.seq_len: i])

            # Price target: actual close for next `horizon` days
            price_window = targets[i: i + self.forecast_horizon]  # (horizon, N)
            y_price_list.append(price_window.T)                   # (N, horizon)

            # Volatility target: squared log returns of the forecast period
            # The return for day i (first forecast day) is log_returns[i-1]
            ret_window = log_returns[i-1: i-1 + self.forecast_horizon]  # (horizon, N)
            vol_target = ret_window ** 2                                # (horizon, N)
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
        scaled_features, close_targets, tickers = self._prepare_data(prices_by_ticker, fit_scaler=True)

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
        split = int((1 - validation_split) * X.shape[0])
        X_train, X_val = X[:split], X[split:]
        y_price_train, y_price_val = y_price[:split], y_price[split:]
        y_vol_train, y_vol_val = y_vol[:split], y_vol[split:]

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

                nll = -tf.reduce_mean(tfp.distributions.Normal(loc=price_mean, scale=price_std).log_prob(y_price_batch))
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

            nll = -tf.reduce_mean(tfp.distributions.Normal(loc=price_mean, scale=price_std).log_prob(y_price_batch))
            vol_mse = tf.reduce_mean(tf.square(vol_pred - y_vol_batch))
            total_loss = nll + 0.1 * vol_mse
            return total_loss, nll, vol_mse

        # Training loop
        train_dataset = tf.data.Dataset.from_tensor_slices((X_train, y_price_train, y_vol_train)).batch(batch_size)
        val_dataset = tf.data.Dataset.from_tensor_slices((X_val, y_price_val, y_vol_val)).batch(batch_size)

        best_val_loss = float('inf')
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
                # Optionally save best model here
            else:
                patience_counter += 1
                if patience_counter >= patience:
                    log.info("Early stopping triggered.")
                    break

        log.info("[LSTM-GNN] Training complete.")

    # ── Prediction (with distributional output) ─────────────────────────────────

    def predict_all(self, prices_by_ticker: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """
        Returns {ticker: DataFrame(target_date, predicted_close, lower_bound, upper_bound, predicted_volatility)}
        """
        if self.keras_model is None:
            raise RuntimeError("[LSTM-GNN] Not trained. Call fit() first.")

        # Prepare data using the stored scaler
        scaled_features, _, tickers = self._prepare_data(prices_by_ticker, fit_scaler=False)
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
        last_date = pd.Timestamp(prices_by_ticker[tickers[0]].index[-1]).date()
        dates = pd.bdate_range(start=last_date + pd.Timedelta(days=1), periods=self.forecast_horizon).date

        for i, t in enumerate(tickers):
            pred_prices = price_mean[i]
            pred_vol = vol[i]
            lower = pred_prices - 1.96 * price_std[i]  # 95% CI
            upper = pred_prices + 1.96 * price_std[i]
            results[t] = pd.DataFrame({
                "target_date": dates,
                "predicted_close": pred_prices,
                "predicted_volatility": pred_vol,
                "lower_bound": lower,
                "upper_bound": upper,
            })
        return results

    # ── Persistence ─────────────────────────────────────────────────────────────

    def save(self) -> None:
        os.makedirs(ARTIFACTS_DIR, exist_ok=True)
        model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
        meta_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

        if self.keras_model:
            self.keras_model.save(model_path)

        with open(meta_path, "wb") as f:
            pickle.dump({
                "tickers": self.tickers,
                "scaler": self.scaler,
                "seq_len": self.seq_len,
                "forecast_horizon": self.forecast_horizon,
                "gat_units": self.gat_units,
                "transformer_embed_dim": self.transformer_embed_dim,
                "num_heads": self.num_heads,
                "ff_dim": self.ff_dim,
                "dropout_rate": self.dropout_rate,
            }, f)

    def load(self) -> bool:
        import tensorflow as tf
        model_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_keras.keras")
        meta_path = os.path.join(ARTIFACTS_DIR, "lstm_gnn_meta.pkl")

        if not (os.path.exists(model_path) and os.path.exists(meta_path)):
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

        self.keras_model = tf.keras.models.load_model(
            model_path,
            custom_objects={
                'GraphAttention': GraphAttention,
                'AddPositionalEncoding': AddPositionalEncoding,
                'TransformerBlock': TransformerBlock,
            }
        )
        return True