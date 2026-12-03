"""Abnormal Electricity Consumption Detection Pipeline (Isolation Forest, LOF, Statistical Z-Score)."""
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler

from .feature_engineering import InsufficientDataError, bool_int_col_or_default, numeric_col_or_default
from .model_persistence import save_model_artifact


ANOMALY_METHODS = ["ISOLATION_FOREST", "LOCAL_OUTLIER_FACTOR", "STATISTICAL_ZSCORE"]


def _classify_risk(abs_dev_pct: float, score: float) -> str:
    if abs_dev_pct >= 120.0 or score >= 0.85:
        return "CRITICAL"
    if abs_dev_pct >= 75.0 or score >= 0.65:
        return "HIGH"
    if abs_dev_pct >= 40.0 or score >= 0.45:
        return "MEDIUM"
    return "LOW"


def _infer_anomaly_type(recorded: float, expected: float, prev_val: float | None) -> str:
    if recorded <= 0.05 and expected >= 3.0:
        return "METER_READING_ISSUE"
    if prev_val is not None and prev_val > 0 and recorded >= prev_val * 2.2:
        return "SUDDEN_SPIKE"
    if prev_val is not None and prev_val > 2.0 and recorded <= prev_val * 0.25:
        return "SUDDEN_DROP"
    if recorded > expected * 1.6:
        return "HIGH_USAGE"
    if recorded < expected * 0.4:
        return "SEASONAL_DEVIATION"
    return "IRREGULAR_PATTERN"


def detect_consumption_anomalies(
    records_df: pd.DataFrame,
    method: str = "ISOLATION_FOREST",
    contamination: float = 0.05,
    z_threshold: float = 2.6,
    version_tag: str = "v1.0.0",
) -> dict:
    """
    Detect abnormal consumption patterns per consumer while computing expected baseline,
    deviation percentage, anomaly score, risk classification, and pattern type.
    Anomalies are strictly flagged as indicators requiring verification—never theft conclusions.
    """
    if len(records_df) < 10:
        raise InsufficientDataError(
            f"Insufficient consumption records ({len(records_df)}) for anomaly detection. At least 10 records are needed."
        )

    df = records_df.copy()
    df["reading_date"] = pd.to_datetime(df["reading_date"])
    df = df.sort_values(["consumer_id", "reading_date"]).reset_index(drop=True)
    df["temperature_c"] = numeric_col_or_default(df, "temperature_c", 29.0)
    df["is_weekend"] = bool_int_col_or_default(df, "is_weekend", 0)
    df["month"] = df["reading_date"].dt.month

    # Consumer baseline expectation
    stats_c = df.groupby("consumer_id")["consumption_kwh"].agg(["median", "mean", "std"]).rename(
        columns={"median": "c_median", "mean": "c_mean", "std": "c_std"}
    )
    df = df.merge(stats_c, on="consumer_id", how="left")
    df["c_std"] = df["c_std"].fillna(1.0).replace(0, 1.0)
    df["prev_kwh"] = df.groupby("consumer_id")["consumption_kwh"].shift(1)
    df["z_score"] = ((df["consumption_kwh"] - df["c_mean"]) / df["c_std"]).abs()
    df["ratio_to_median"] = df["consumption_kwh"] / df["c_median"].replace(0, 1.0)

    feature_cols = ["consumption_kwh", "ratio_to_median", "z_score", "temperature_c", "is_weekend", "month"]
    X = df[feature_cols].fillna(0.0).to_numpy(dtype=float)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    chosen = method.upper()
    artifact_path = ""
    contamination = min(0.25, max(0.01, float(contamination)))

    if chosen == "LOCAL_OUTLIER_FACTOR":
        n_neighbors = min(20, max(5, len(df) // 10))
        lof = LocalOutlierFactor(n_neighbors=n_neighbors, contamination=contamination)
        preds = lof.fit_predict(X_scaled)
        raw_scores = -lof.negative_outlier_factor_
        min_s, max_s = float(raw_scores.min()), float(raw_scores.max())
        norm_scores = (raw_scores - min_s) / (max_s - min_s + 1e-9)
        is_anomaly = preds == -1
    elif chosen == "STATISTICAL_ZSCORE":
        norm_scores = np.clip(df["z_score"].to_numpy() / max(z_threshold * 1.5, 1.0), 0.0, 1.0)
        is_anomaly = (df["z_score"].to_numpy() >= z_threshold) | (df["consumption_kwh"].to_numpy() <= 0.05)
    else:
        chosen = "ISOLATION_FOREST"
        iso = IsolationForest(n_estimators=150, contamination=contamination, random_state=42)
        preds = iso.fit_predict(X_scaled)
        raw_scores = -iso.decision_function(X_scaled)
        min_s, max_s = float(raw_scores.min()), float(raw_scores.max())
        norm_scores = (raw_scores - min_s) / (max_s - min_s + 1e-9)
        is_anomaly = preds == -1
        artifact_path = save_model_artifact(
            {"model": iso, "scaler": scaler, "feature_columns": feature_cols, "method": chosen},
            f"anomaly_iforest_{version_tag}.joblib",
        )

    df["anomaly_score"] = np.round(norm_scores, 4)
    df["is_anomaly"] = is_anomaly

    flagged = df[df["is_anomaly"]].copy()
    anomalies = []
    for _, row in flagged.iterrows():
        expected = float(row["c_median"]) if row["c_median"] > 0 else float(row["c_mean"])
        recorded = float(row["consumption_kwh"])
        dev_pct = ((recorded - expected) / expected * 100.0) if expected > 0 else 0.0
        score = float(row["anomaly_score"])
        prev_v = float(row["prev_kwh"]) if pd.notnull(row["prev_kwh"]) else None
        anomalies.append({
            "record_id": int(row["id"]) if "id" in row and pd.notnull(row["id"]) else None,
            "consumer_id": str(row["consumer_id"]),
            "meter_id": str(row.get("meter_id", "")),
            "detection_date": str(row["reading_date"].date()),
            "recorded_kwh": round(recorded, 2),
            "expected_kwh": round(expected, 2),
            "deviation_pct": round(dev_pct, 2),
            "anomaly_score": round(score, 4),
            "detection_method": chosen,
            "risk_level": _classify_risk(abs(dev_pct), score),
            "anomaly_type": _infer_anomaly_type(recorded, expected, prev_v),
        })

    anomalies.sort(key=lambda x: x["anomaly_score"], reverse=True)
    return {
        "method": chosen,
        "artifact_path": artifact_path,
        "total_records_analyzed": int(len(df)),
        "anomalies_detected": int(len(anomalies)),
        "anomaly_rate_pct": round(len(anomalies) / len(df) * 100.0, 2),
        "anomalies": anomalies,
    }

def summarize_anomaly_risks(anomalies: list[dict]) -> dict[str, int]:
    """Summarize anomaly counts by risk classification tier."""
    counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    for item in anomalies:
        tier = str(item.get("risk_level", "LOW")).upper()
        if tier in counts:
            counts[tier] += 1
    return counts
