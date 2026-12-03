"""Feature Engineering Module for Supervised Regression, Time-Series & Clustering."""
import numpy as np
import pandas as pd


class InsufficientDataError(ValueError):
    """Raised when dataset lacks sufficient records for reliable ML training or forecasting."""


CATEGORY_ENCODING = {
    "RESIDENTIAL": 1,
    "COMMERCIAL": 2,
    "INSTITUTIONAL": 3,
    "AGRICULTURAL": 4,
    "INDUSTRIAL": 5,
}


def numeric_col_or_default(df: pd.DataFrame, col: str, default: float) -> pd.Series:
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").fillna(default)
    return pd.Series(default, index=df.index, dtype=float)


def bool_int_col_or_default(df: pd.DataFrame, col: str, default: int = 0) -> pd.Series:
    if col in df.columns:
        return df[col].fillna(bool(default)).astype(int)
    return pd.Series(default, index=df.index, dtype=int)


def build_monthly_bill_features(records_df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """
    Transform consumption records DataFrame into monthly consumer-level feature matrix
    for monthly kWh & bill prediction.
    """
    if records_df.empty:
        raise InsufficientDataError("No consumption records found to engineer monthly billing features.")

    df = records_df.copy()
    df["reading_date"] = pd.to_datetime(df["reading_date"])
    if "month" not in df.columns:
        df["month"] = df["reading_date"].dt.month
    if "year" not in df.columns:
        df["year"] = df["reading_date"].dt.year
    df["temperature_c"] = numeric_col_or_default(df, "temperature_c", 29.0)
    df["humidity_pct"] = numeric_col_or_default(df, "humidity_pct", 58.0)
    df["is_peak_hour"] = bool_int_col_or_default(df, "is_peak_hour", 0)
    df["is_weekend"] = bool_int_col_or_default(df, "is_weekend", 0)
    df["sanctioned_load_kw"] = numeric_col_or_default(df, "sanctioned_load_kw", 3.0)
    df["household_size"] = numeric_col_or_default(df, "household_size", 4.0)
    cat_series = df["consumer_category"] if "consumer_category" in df.columns else pd.Series("RESIDENTIAL", index=df.index)
    df["category_code"] = cat_series.map(CATEGORY_ENCODING).fillna(1).astype(int)

    monthly = (
        df.groupby(["consumer_id", "year", "month"], as_index=False)
        .agg(
            monthly_kwh=("consumption_kwh", "sum"),
            reading_days=("reading_date", "nunique"),
            avg_daily_kwh=("consumption_kwh", "mean"),
            avg_temp_c=("temperature_c", "mean"),
            avg_humidity=("humidity_pct", "mean"),
            peak_share=("is_peak_hour", "mean"),
            weekend_share=("is_weekend", "mean"),
            sanctioned_load_kw=("sanctioned_load_kw", "first"),
            household_size=("household_size", "first"),
            category_code=("category_code", "first"),
        )
        .sort_values(["consumer_id", "year", "month"])
    )

    # Normalize partial months to 30-day equivalent only if at least 5 days exist, keep actual as target
    monthly["prev_month_kwh"] = monthly.groupby("consumer_id")["monthly_kwh"].shift(1)
    monthly["rolling_3m_kwh"] = (
        monthly.groupby("consumer_id")["monthly_kwh"]
        .transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    )
    monthly["prev_month_kwh"] = monthly["prev_month_kwh"].fillna(monthly["avg_daily_kwh"] * 30.0)
    monthly["rolling_3m_kwh"] = monthly["rolling_3m_kwh"].fillna(monthly["prev_month_kwh"])
    monthly["month_sin"] = np.sin(2 * np.pi * monthly["month"] / 12.0)
    monthly["month_cos"] = np.cos(2 * np.pi * monthly["month"] / 12.0)

    feature_cols = [
        "month",
        "month_sin",
        "month_cos",
        "reading_days",
        "avg_daily_kwh",
        "prev_month_kwh",
        "rolling_3m_kwh",
        "avg_temp_c",
        "avg_humidity",
        "peak_share",
        "weekend_share",
        "sanctioned_load_kw",
        "household_size",
        "category_code",
    ]
    return monthly, feature_cols


def build_daily_demand_series(records_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate raw consumption records into a continuous daily grid demand series."""
    if records_df.empty:
        raise InsufficientDataError("No consumption records available for demand series construction.")

    df = records_df.copy()
    df["reading_date"] = pd.to_datetime(df["reading_date"])
    df["temperature_c"] = numeric_col_or_default(df, "temperature_c", 29.0)
    df["humidity_pct"] = numeric_col_or_default(df, "humidity_pct", 58.0)

    daily = (
        df.groupby("reading_date", as_index=False)
        .agg(
            total_demand_kwh=("consumption_kwh", "sum"),
            active_consumers=("consumer_id", "nunique"),
            avg_temp_c=("temperature_c", "mean"),
            avg_humidity=("humidity_pct", "mean"),
        )
        .sort_values("reading_date")
    )

    # Reindex continuous daily timeline
    full_idx = pd.date_range(daily["reading_date"].min(), daily["reading_date"].max(), freq="D")
    daily = daily.set_index("reading_date").reindex(full_idx)
    daily.index.name = "reading_date"
    daily["total_demand_kwh"] = daily["total_demand_kwh"].interpolate(method="linear").ffill().bfill()
    daily["active_consumers"] = daily["active_consumers"].ffill().bfill().fillna(1)
    daily["avg_temp_c"] = daily["avg_temp_c"].interpolate(method="linear").ffill().bfill().fillna(29.0)
    daily["avg_humidity"] = daily["avg_humidity"].interpolate(method="linear").ffill().bfill().fillna(58.0)
    daily = daily.reset_index()

    daily["day_of_week"] = daily["reading_date"].dt.dayofweek
    daily["is_weekend"] = (daily["day_of_week"] >= 5).astype(int)
    daily["month"] = daily["reading_date"].dt.month
    daily["day_of_year"] = daily["reading_date"].dt.dayofyear
    daily["lag_1"] = daily["total_demand_kwh"].shift(1).bfill()
    daily["lag_7"] = daily["total_demand_kwh"].shift(7).fillna(daily["lag_1"])
    daily["rolling_7"] = daily["total_demand_kwh"].rolling(7, min_periods=1).mean()
    return daily


def build_household_clustering_features(records_df: pd.DataFrame) -> pd.DataFrame:
    """Engineer per-household behavioral features for K-Means clustering."""
    if records_df.empty:
        raise InsufficientDataError("No consumption records available for household clustering.")

    df = records_df.copy()
    df["reading_date"] = pd.to_datetime(df["reading_date"])
    if "month" not in df.columns:
        df["month"] = df["reading_date"].dt.month
    df["is_peak_hour"] = bool_int_col_or_default(df, "is_peak_hour", 0)
    df["is_weekend"] = bool_int_col_or_default(df, "is_weekend", 0)

    # Daily per consumer first so multi-reading days aggregate accurately
    daily_c = (
        df.groupby(["consumer_id", "reading_date", "month"], as_index=False)
        .agg(
            daily_kwh=("consumption_kwh", "sum"),
            peak_share=("is_peak_hour", "mean"),
            is_weekend=("is_weekend", "max"),
        )
    )

    monthly_c = daily_c.groupby(["consumer_id", "month"], as_index=False)["daily_kwh"].mean()
    seasonal = (
        monthly_c.groupby("consumer_id")["daily_kwh"]
        .agg(lambda s: float(s.max() - s.min()) if len(s) > 1 else 0.0)
        .rename("seasonal_range")
    )

    weekend_avg = (
        daily_c[daily_c["is_weekend"] == 1].groupby("consumer_id")["daily_kwh"].mean().rename("wknd_mean")
    )
    weekday_avg = (
        daily_c[daily_c["is_weekend"] == 0].groupby("consumer_id")["daily_kwh"].mean().rename("wkdy_mean")
    )

    agg = daily_c.groupby("consumer_id", as_index=False).agg(
        avg_daily_kwh=("daily_kwh", "mean"),
        std_daily_kwh=("daily_kwh", "std"),
        max_daily_kwh=("daily_kwh", "max"),
        peak_ratio=("peak_share", "mean"),
        days_observed=("reading_date", "nunique"),
    )
    agg["std_daily_kwh"] = agg["std_daily_kwh"].fillna(0.0)
    agg = agg.merge(seasonal, on="consumer_id", how="left")
    agg = agg.merge(weekend_avg, on="consumer_id", how="left")
    agg = agg.merge(weekday_avg, on="consumer_id", how="left")
    agg["seasonal_range"] = agg["seasonal_range"].fillna(0.0)
    agg["weekend_ratio"] = (
        agg["wknd_mean"].fillna(agg["avg_daily_kwh"])
        / agg["wkdy_mean"].replace(0, np.nan).fillna(agg["avg_daily_kwh"]).replace(0, 1.0)
    ).clip(0.2, 3.0)
    agg["cv_score"] = (agg["std_daily_kwh"] / agg["avg_daily_kwh"].replace(0, 1.0)).clip(0, 5.0)
    return agg

def validate_feature_matrix(df: pd.DataFrame, feature_cols: list[str]) -> dict:
    """Check engineered feature columns for missing or non-finite values."""
    missing_cols = [c for c in feature_cols if c not in df.columns]
    if missing_cols:
        return {"valid": False, "missing_columns": missing_cols, "non_finite_counts": {}}
    sub = df[feature_cols].apply(pd.to_numeric, errors="coerce")
    non_finite = {c: int((~np.isfinite(sub[c])).sum()) for c in feature_cols if (~np.isfinite(sub[c])).any()}
    return {"valid": len(non_finite) == 0, "missing_columns": [], "non_finite_counts": non_finite}
