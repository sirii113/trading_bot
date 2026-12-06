"""Chronological Scikit-learn ML pipeline with zero look-ahead bias and model versioning."""

from __future__ import annotations

import json
import math
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config.settings import get_settings
from database.db import Database, utc_now_iso
from indicators.technical import atr, bollinger_bands, ema, macd, rsi, stochastic

FEATURE_COLUMNS = [
    "ret_1",
    "ret_3",
    "ret_6",
    "volatility_10",
    "ema_spread_pct",
    "rsi_14",
    "macd_hist_pct",
    "bb_pct_b",
    "atr_pct",
    "stoch_k",
    "vol_ratio_20",
]

MODEL_DISCLAIMER = (
    "Model confidence reflects out-of-sample classification score, NOT guaranteed probability of profit. "
    "AI signals never bypass backend risk validation."
)


def build_feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Construct strictly causal (backward-looking) technical features from OHLCV data."""
    close = df["close"].astype(float)
    vol = df["volume"].astype(float)

    f = pd.DataFrame(index=df.index)
    f["ret_1"] = close.pct_change(1)
    f["ret_3"] = close.pct_change(3)
    f["ret_6"] = close.pct_change(6)
    f["volatility_10"] = f["ret_1"].rolling(10, min_periods=10).std()

    ema_fast = ema(close, 12)
    ema_slow = ema(close, 26)
    f["ema_spread_pct"] = (ema_fast - ema_slow) / close.replace(0.0, np.nan)

    f["rsi_14"] = rsi(close, 14) / 100.0
    _, _, hist = macd(close, 12, 26, 9)
    f["macd_hist_pct"] = hist / close.replace(0.0, np.nan)

    bb_up, _, bb_low = bollinger_bands(close, 20, 2.0)
    bb_width = (bb_up - bb_low).replace(0.0, np.nan)
    f["bb_pct_b"] = (close - bb_low) / bb_width

    atr_val = atr(df, 14)
    f["atr_pct"] = atr_val / close.replace(0.0, np.nan)

    k, _ = stochastic(df, 14, 3)
    f["stoch_k"] = k / 100.0

    vol_sma = vol.rolling(20, min_periods=20).mean().replace(0.0, np.nan)
    f["vol_ratio_20"] = vol / vol_sma
    return f


def build_supervised_dataset(
    df: pd.DataFrame, horizon: int = 1
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Create aligned (X, y, forward_returns) with strictly chronological future target."""
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    features = build_feature_matrix(df)
    close = df["close"].astype(float)
    fwd_ret = close.shift(-horizon) / close - 1.0
    target = (fwd_ret > 0.0).astype(int)

    valid_mask = features.notna().all(axis=1) & fwd_ret.notna()
    X = features.loc[valid_mask, FEATURE_COLUMNS].copy()
    y = target.loc[valid_mask].copy()
    r = fwd_ret.loc[valid_mask].copy()
    return X, y, r


def _build_estimator(model_type: str) -> Pipeline:
    if model_type == "random_forest":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=120, max_depth=6, min_samples_leaf=5, random_state=42
                    ),
                ),
            ]
        )
    if model_type == "gradient_boosting":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    GradientBoostingClassifier(
                        n_estimators=100, max_depth=3, learning_rate=0.05, random_state=42
                    ),
                ),
            ]
        )
    if model_type == "logistic_regression":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=500, C=0.5, random_state=42)),
            ]
        )
    raise ValueError(f"Unsupported model_type: {model_type}")


class MLService:
    """Trains, evaluates, versions, and serves Scikit-learn trading models."""

    def __init__(self, db: Database, models_dir: Path | None = None) -> None:
        self.db = db
        self.models_dir = models_dir or get_settings().models_dir
        self.models_dir.mkdir(parents=True, exist_ok=True)

    def train_and_evaluate(
        self,
        df: pd.DataFrame,
        symbol: str,
        timeframe: str = "1h",
        model_type: str = "random_forest",
        horizon: int = 1,
        train_ratio: float = 0.75,
    ) -> dict[str, Any]:
        """Train with strict chronological split (no shuffling) and persist versioned artifact."""
        X, y, fwd_ret = build_supervised_dataset(df, horizon=horizon)
        if len(X) < 40:
            raise ValueError(f"Insufficient clean rows ({len(X)}) for chronological ML training; need >= 40.")

        split_idx = int(len(X) * train_ratio)
        if split_idx < 25 or len(X) - split_idx < 10:
            raise ValueError("Train/test split too small for evaluation.")

        X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
        r_test = fwd_ret.iloc[split_idx:]

        pipeline = _build_estimator(model_type)
        pipeline.fit(X_train, y_train)

        y_pred = pipeline.predict(X_test)

        acc = float(accuracy_score(y_test, y_pred))
        prec = float(precision_score(y_test, y_pred, zero_division=0))
        rec = float(recall_score(y_test, y_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_pred, zero_division=0))

        # Out-of-sample financial simulation (long when pred == 1, flat when pred == 0, net 4 bps fee on trades)
        positions = pd.Series(y_pred, index=r_test.index, dtype=float)
        turnover = positions.diff().abs().fillna(positions.iloc[0])
        strat_rets = positions * r_test - turnover * 0.0004
        cum_strat = float((1.0 + strat_rets).prod() - 1.0) * 100.0
        cum_bh = float((1.0 + r_test).prod() - 1.0) * 100.0
        std_ret = float(strat_rets.std(ddof=0))
        sharpe = (
            float((strat_rets.mean() / std_ret) * math.sqrt(252))
            if std_ret > 1e-12
            else 0.0
        )
        buy_mask = positions == 1.0
        win_rate_buys = (
            float((r_test[buy_mask] > 0).mean()) * 100.0 if buy_mask.any() else 0.0
        )

        # Feature importances / coefficients
        clf = pipeline.named_steps["clf"]
        if hasattr(clf, "feature_importances_"):
            raw_imp = clf.feature_importances_
        elif hasattr(clf, "coef_"):
            raw_imp = np.abs(clf.coef_[0])
        else:
            raw_imp = np.ones(len(FEATURE_COLUMNS)) / len(FEATURE_COLUMNS)

        total_imp = float(np.sum(raw_imp)) or 1.0
        importances = {
            col: round(float(val / total_imp), 4)
            for col, val in sorted(
                zip(FEATURE_COLUMNS, raw_imp, strict=False), key=lambda item: item[1], reverse=True
            )
        }

        version = datetime.now(timezone.utc).strftime("v%Y%m%d%H%M%S")
        model_name = f"{symbol}_{timeframe}_{model_type}"
        artifact_path = self.models_dir / f"{model_name}_{version}.pkl"
        with open(artifact_path, "wb") as f:
            pickle.dump(pipeline, f)

        metrics = {
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "oos_strategy_return_pct": round(cum_strat, 3),
            "oos_buy_hold_return_pct": round(cum_bh, 3),
            "oos_sharpe_ratio": round(sharpe, 3),
            "oos_buy_win_rate_pct": round(win_rate_buys, 2),
        }
        target_def = f"Binary next-{horizon}-bar positive close return (close[t+{horizon}] > close[t])"

        model_id = self.db.execute(
            """
            INSERT INTO ml_models (
                model_name, model_type, version, symbol, timeframe,
                target_definition, metrics_json, feature_importances_json, artifact_path, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                model_name,
                model_type,
                version,
                symbol.upper(),
                timeframe,
                target_def,
                json.dumps(metrics),
                json.dumps(importances),
                str(artifact_path),
                utc_now_iso(),
            ),
        )

        # Latest bar prediction
        latest_features = build_feature_matrix(df).iloc[[-1]][FEATURE_COLUMNS]
        if latest_features.isna().any(axis=1).iloc[0]:
            latest_pred = {"signal": "HOLD", "confidence": 0.5, "prob_up": 0.5}
        else:
            p_up = float(pipeline.predict_proba(latest_features)[0, 1])
            sig = "BUY" if p_up >= 0.55 else ("SELL" if p_up <= 0.45 else "HOLD")
            latest_pred = {
                "signal": sig,
                "confidence": round(max(p_up, 1.0 - p_up), 4),
                "prob_up": round(p_up, 4),
            }

        return {
            "id": model_id,
            "model_name": model_name,
            "model_type": model_type,
            "version": version,
            "symbol": symbol.upper(),
            "timeframe": timeframe,
            "target_definition": target_def,
            "metrics": metrics,
            "feature_importances": importances,
            "latest_prediction": latest_pred,
            "disclaimer": MODEL_DISCLAIMER,
        }

    def compare_models(
        self, df: pd.DataFrame, symbol: str, timeframe: str = "1h"
    ) -> list[dict[str, Any]]:
        """Train and compare RandomForest, GradientBoosting, and LogisticRegression chronologically."""
        results = []
        for mtype in ("random_forest", "gradient_boosting", "logistic_regression"):
            results.append(self.train_and_evaluate(df, symbol=symbol, timeframe=timeframe, model_type=mtype))
        return results

    def list_models(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.db.fetch_all(
            "SELECT * FROM ml_models ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        for r in rows:
            r["metrics"] = json.loads(r.pop("metrics_json"))
            r["feature_importances"] = json.loads(r.pop("feature_importances_json"))
            r["disclaimer"] = MODEL_DISCLAIMER
        return rows
