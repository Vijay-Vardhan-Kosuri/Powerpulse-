"""K-Means Household Consumption Clustering Pipeline."""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from .feature_engineering import InsufficientDataError, build_household_clustering_features
from .model_persistence import save_model_artifact


def run_household_clustering(
    records_df: pd.DataFrame,
    n_clusters: int = 4,
    version_tag: str = "v1.0.0",
) -> dict:
    """
    Cluster households by consumption magnitude, variability, peak share, weekend ratio,
    and seasonal swing. Labels are derived strictly from observed cluster centroid metrics.
    """
    feat_df = build_household_clustering_features(records_df)
    n_households = len(feat_df)
    if n_households < 4:
        raise InsufficientDataError(
            f"Insufficient distinct consumers ({n_households}) for K-Means clustering. At least 4 households are required."
        )

    k = max(2, min(int(n_clusters), n_households - 1, 6))
    feature_cols = ["avg_daily_kwh", "std_daily_kwh", "peak_ratio", "weekend_ratio", "seasonal_range"]
    X = feat_df[feature_cols].fillna(0.0).to_numpy(dtype=float)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = kmeans.fit_predict(X_scaled)
    feat_df["cluster_id"] = labels

    sil_score = round(float(silhouette_score(X_scaled, labels)), 4) if k < n_households else 0.0

    # Characterize clusters from actual centroids (never blind assumptions)
    cluster_summary = (
        feat_df.groupby("cluster_id", as_index=False)
        .agg(
            consumer_count=("consumer_id", "count"),
            centroid_avg_kwh=("avg_daily_kwh", "mean"),
            centroid_std_kwh=("std_daily_kwh", "mean"),
            centroid_seasonal_range=("seasonal_range", "mean"),
            centroid_peak_ratio=("peak_ratio", "mean"),
            centroid_cv=("cv_score", "mean"),
        )
        .sort_values("centroid_avg_kwh")
        .reset_index(drop=True)
    )

    overall_median_cv = float(feat_df["cv_score"].median())
    overall_median_seasonal = float(feat_df["seasonal_range"].median())

    label_map = {}
    n_c = len(cluster_summary)
    for rank, row in cluster_summary.iterrows():
        cid = int(row["cluster_id"])
        if rank == 0:
            base = "Low Consumption"
        elif rank == n_c - 1:
            base = "High Consumption"
        else:
            base = "Moderate Consumption"

        if row["centroid_cv"] > max(0.55, overall_median_cv * 1.4):
            qualifier = "Irregular Variability"
        elif row["centroid_seasonal_range"] > max(4.0, overall_median_seasonal * 1.35):
            qualifier = "Seasonal Swing"
        else:
            qualifier = "Steady Profile"

        label_map[cid] = f"{base} ({qualifier})"

    feat_df["cluster_label"] = feat_df["cluster_id"].map(label_map)

    artifact_path = save_model_artifact(
        {"model": kmeans, "scaler": scaler, "feature_columns": feature_cols, "label_map": label_map},
        f"household_kmeans_{version_tag}.joblib",
    )

    clusters_meta = [
        {
            "cluster_id": int(row["cluster_id"]),
            "cluster_label": label_map[int(row["cluster_id"])],
            "consumer_count": int(row["consumer_count"]),
            "centroid_avg_daily_kwh": round(float(row["centroid_avg_kwh"]), 2),
            "centroid_std_kwh": round(float(row["centroid_std_kwh"]), 2),
            "centroid_seasonal_range": round(float(row["centroid_seasonal_range"]), 2),
            "centroid_peak_ratio": round(float(row["centroid_peak_ratio"]), 3),
        }
        for _, row in cluster_summary.iterrows()
    ]

    assignments = [
        {
            "consumer_id": str(row["consumer_id"]),
            "cluster_id": int(row["cluster_id"]),
            "cluster_label": str(row["cluster_label"]),
            "avg_daily_kwh": round(float(row["avg_daily_kwh"]), 2),
            "peak_ratio": round(float(row["peak_ratio"]), 3),
            "variance_score": round(float(row["cv_score"]), 3),
            "seasonal_index": round(float(row["seasonal_range"]), 2),
        }
        for _, row in feat_df.iterrows()
    ]

    return {
        "n_clusters": k,
        "silhouette_score": sil_score,
        "consumer_count": int(n_households),
        "artifact_path": artifact_path,
        "clusters": clusters_meta,
        "assignments": assignments,
    }

def get_cluster_distribution(assignments: list[dict]) -> dict[str, int]:
    """Count assigned households per characterized cluster label."""
    dist: dict[str, int] = {}
    for row in assignments:
        lbl = str(row.get("cluster_label", "Unassigned"))
        dist[lbl] = dist.get(lbl, 0) + 1
    return dist
