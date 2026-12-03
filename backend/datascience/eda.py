"""Exploratory Data Analysis (EDA) Module."""
import numpy as np
import pandas as pd


def compute_eda_summary(df: pd.DataFrame) -> dict:
    """Compute statistical summary, distributions, correlations, and temporal patterns."""
    if df.empty:
        return {"insufficient_data": True, "message": "No consumption records available for EDA."}

    kwh = pd.to_numeric(df["consumption_kwh"], errors="coerce").dropna()
    if kwh.empty:
        return {"insufficient_data": True, "message": "No numeric consumption values available."}

    q1, q3 = float(kwh.quantile(0.25)), float(kwh.quantile(0.75))
    iqr = q3 - q1
    outlier_count = int(((kwh < q1 - 1.5 * iqr) | (kwh > q3 + 1.5 * iqr)).sum())

    summary_stats = {
        "record_count": int(len(df)),
        "consumer_count": int(df["consumer_id"].nunique()) if "consumer_id" in df.columns else 0,
        "mean_kwh": round(float(kwh.mean()), 3),
        "median_kwh": round(float(kwh.median()), 3),
        "std_kwh": round(float(kwh.std(ddof=0)), 3),
        "min_kwh": round(float(kwh.min()), 3),
        "q25_kwh": round(q1, 3),
        "q75_kwh": round(q3, 3),
        "p95_kwh": round(float(kwh.quantile(0.95)), 3),
        "max_kwh": round(float(kwh.max()), 3),
        "iqr_outlier_count": outlier_count,
    }

    # Histogram buckets
    counts, bin_edges = np.histogram(kwh, bins=10)
    histogram = [
        {
            "range": f"{round(float(bin_edges[i]), 1)}-{round(float(bin_edges[i+1]), 1)}",
            "count": int(counts[i]),
        }
        for i in range(len(counts))
    ]

    # Correlation matrix on numeric columns
    num_cols = [c for c in ["consumption_kwh", "tariff_rate", "temperature_c", "humidity_pct", "day_of_week", "month"] if c in df.columns]
    corr_matrix = {}
    if len(num_cols) >= 2:
        corr_df = df[num_cols].apply(pd.to_numeric, errors="coerce").corr().fillna(0).round(3)
        corr_matrix = corr_df.to_dict()

    # Category summary
    category_summary = []
    if "consumer_category" in df.columns:
        grp = df.groupby("consumer_category")["consumption_kwh"].agg(["count", "mean", "sum", "max"]).reset_index()
        category_summary = [
            {
                "category": row["consumer_category"],
                "records": int(row["count"]),
                "avg_kwh": round(float(row["mean"]), 2),
                "total_kwh": round(float(row["sum"]), 2),
                "max_kwh": round(float(row["max"]), 2),
            }
            for _, row in grp.iterrows()
        ]

    # Monthly pattern
    monthly_pattern = []
    if "month" in df.columns:
        m_grp = df.groupby("month")["consumption_kwh"].agg(["mean", "sum"]).reset_index().sort_values("month")
        monthly_pattern = [
            {
                "month": int(row["month"]),
                "avg_kwh": round(float(row["mean"]), 2),
                "total_kwh": round(float(row["sum"]), 2),
            }
            for _, row in m_grp.iterrows()
        ]

    # Weekday vs Weekend
    weekend_comparison = []
    if "is_weekend" in df.columns:
        w_grp = df.groupby("is_weekend")["consumption_kwh"].agg(["count", "mean", "sum"]).reset_index()
        weekend_comparison = [
            {
                "segment": "Weekend" if bool(row["is_weekend"]) else "Weekday",
                "records": int(row["count"]),
                "avg_kwh": round(float(row["mean"]), 2),
                "total_kwh": round(float(row["sum"]), 2),
            }
            for _, row in w_grp.iterrows()
        ]

    return {
        "insufficient_data": False,
        "summary_stats": summary_stats,
        "histogram": histogram,
        "correlation_matrix": corr_matrix,
        "category_summary": category_summary,
        "monthly_pattern": monthly_pattern,
        "weekend_comparison": weekend_comparison,
    }

def compute_hourly_profile(df: pd.DataFrame) -> list[dict]:
    """Compute average and max kWh grouped by reading hour when reading_time exists."""
    if df.empty or "reading_time" not in df.columns or not df["reading_time"].notna().any():
        return []
    t_df = df[df["reading_time"].notna()].copy()
    t_df["hour"] = pd.to_datetime(t_df["reading_time"].astype(str), format="mixed", errors="coerce").dt.hour
    t_df = t_df[t_df["hour"].notna()]
    if t_df.empty:
        return []
    grp = t_df.groupby("hour")["consumption_kwh"].agg(["mean", "max", "count"]).reset_index().sort_values("hour")
    return [
        {
            "hour": int(r["hour"]),
            "avg_kwh": round(float(r["mean"]), 2),
            "max_kwh": round(float(r["max"]), 2),
            "records": int(r["count"]),
        }
        for _, r in grp.iterrows()
    ]
