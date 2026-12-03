"""Data Preprocessing Module: Cleaning, Date Parsing, Deduplication, Imputation, Feature Derivation."""
import pandas as pd
import numpy as np

from .validation import apply_column_mapping, REQUIRED_CANONICAL_FIELDS


def preprocess_consumption_dataframe(
    raw_df: pd.DataFrame,
    column_mapping: dict[str, str] | None = None,
    impute_missing_kwh: bool = True,
) -> tuple[pd.DataFrame, dict, list[dict]]:
    """
    Clean and normalize an uploaded electricity consumption DataFrame.
    Returns (cleaned_df, stats_dict, processing_logs).
    """
    logs = []
    df, used_mapping = apply_column_mapping(raw_df, column_mapping)
    missing_req = [f for f in REQUIRED_CANONICAL_FIELDS if f not in df.columns]
    if missing_req:
        raise ValueError(f"Cannot preprocess dataset; missing required columns: {', '.join(missing_req)}")

    total_rows = len(df)
    logs.append({
        "step": "COLUMN_VALIDATION",
        "level": "INFO",
        "message": f"Mapped {len(used_mapping)} canonical columns across {total_rows} raw rows.",
        "details": {"mapping": used_mapping},
    })

    # Clean consumer_id & meter_id
    df["consumer_id"] = df["consumer_id"].astype(str).str.strip()
    df = df[df["consumer_id"].notna() & (df["consumer_id"] != "") & (df["consumer_id"].str.lower() != "nan")].copy()

    if "meter_id" not in df.columns:
        df["meter_id"] = "MTR-" + df["consumer_id"]
    else:
        df["meter_id"] = df["meter_id"].fillna("MTR-" + df["consumer_id"]).astype(str).str.strip()

    # Handle inconsistent date formats
    parsed_dt = pd.to_datetime(df["date"], errors="coerce", format="mixed")
    invalid_date_count = int(parsed_dt.isna().sum())
    if invalid_date_count > 0:
        logs.append({
            "step": "DATE_PARSING",
            "level": "WARNING",
            "message": f"Dropped {invalid_date_count} rows with invalid/unparseable date values.",
            "details": {"invalid_date_rows": invalid_date_count},
        })
    df["_parsed_dt"] = parsed_dt
    df = df[df["_parsed_dt"].notna()].copy()
    df["reading_date"] = df["_parsed_dt"].dt.date

    # Time extraction (if provided or embedded in timestamp)
    if "time" in df.columns:
        parsed_time = pd.to_datetime(df["time"].astype(str), errors="coerce", format="mixed")
        df["reading_time"] = parsed_time.dt.time
        hours = parsed_time.dt.hour.fillna(12).astype(int)
    else:
        has_time = (df["_parsed_dt"].dt.hour != 0) | (df["_parsed_dt"].dt.minute != 0)
        df["reading_time"] = df["_parsed_dt"].dt.time.where(has_time, None)
        hours = df["_parsed_dt"].dt.hour.fillna(12).astype(int)

    # Deduplicate
    dedup_cols = ["consumer_id", "meter_id", "reading_date"]
    if df["reading_time"].notna().any():
        dedup_cols.append("reading_time")
    dup_count = int(df.duplicated(subset=dedup_cols).sum())
    if dup_count > 0:
        df = df.drop_duplicates(subset=dedup_cols, keep="last").copy()
        logs.append({
            "step": "DUPLICATE_CHECK",
            "level": "WARNING",
            "message": f"Removed {dup_count} duplicate consumption records.",
            "details": {"duplicate_rows": dup_count},
        })

    # Consumption kWh cleaning & imputation
    df["consumption_kwh"] = pd.to_numeric(df["consumption_kwh"], errors="coerce")
    negative_mask = df["consumption_kwh"] < 0
    extreme_mask = df["consumption_kwh"] > 100000
    invalid_meter_count = int((negative_mask | extreme_mask).sum())
    if invalid_meter_count > 0:
        df.loc[negative_mask | extreme_mask, "consumption_kwh"] = np.nan
        logs.append({
            "step": "IMPUTATION",
            "level": "WARNING",
            "message": f"Flagged {invalid_meter_count} invalid meter readings (<0 or >100,000 kWh).",
            "details": {"invalid_meter_readings": invalid_meter_count},
        })

    missing_kwh_count = int(df["consumption_kwh"].isna().sum())
    df["data_quality_flag"] = "VALID"
    imputed_count = 0

    if missing_kwh_count > 0:
        if impute_missing_kwh:
            # Group median per consumer, fallback to global median
            consumer_medians = df.groupby("consumer_id")["consumption_kwh"].transform("median")
            global_median = df["consumption_kwh"].median()
            if pd.isna(global_median):
                global_median = 0.0
            missing_mask = df["consumption_kwh"].isna()
            df.loc[missing_mask, "consumption_kwh"] = consumer_medians.loc[missing_mask].fillna(global_median)
            df.loc[missing_mask, "data_quality_flag"] = "IMPUTED"
            imputed_count = int(missing_mask.sum())
            logs.append({
                "step": "IMPUTATION",
                "level": "INFO",
                "message": f"Imputed {imputed_count} missing/invalid consumption values using consumer median.",
                "details": {"imputed_rows": imputed_count},
            })
        else:
            df = df[df["consumption_kwh"].notna()].copy()

    df["consumption_kwh"] = df["consumption_kwh"].round(3)

    # Optional numeric fields with graceful defaults
    if "electricity_tariff" in df.columns:
        df["tariff_rate"] = pd.to_numeric(df["electricity_tariff"], errors="coerce").fillna(5.5).round(2)
    else:
        df["tariff_rate"] = 5.5

    if "temperature" in df.columns:
        df["temperature_c"] = pd.to_numeric(df["temperature"], errors="coerce")
    else:
        df["temperature_c"] = None

    if "humidity" in df.columns:
        df["humidity_pct"] = pd.to_numeric(df["humidity"], errors="coerce")
    else:
        df["humidity_pct"] = None

    # Metadata columns
    for col, default in [
        ("state", ""),
        ("district", ""),
        ("service_area", ""),
        ("consumer_category", "RESIDENTIAL"),
        ("household_type", "2BHK"),
    ]:
        if col not in df.columns:
            df[col] = default
        else:
            df[col] = df[col].fillna(default).astype(str).str.strip()

    # Temporal derivations
    df["day_of_week"] = df["_parsed_dt"].dt.dayofweek.astype(int)
    df["is_weekend"] = df["day_of_week"] >= 5
    df["month"] = df["_parsed_dt"].dt.month.astype(int)
    df["year"] = df["_parsed_dt"].dt.year.astype(int)
    df["is_peak_hour"] = hours.isin([8, 9, 10, 11, 18, 19, 20, 21, 22])
    df["estimated_cost"] = (df["consumption_kwh"] * df["tariff_rate"]).round(2)

    df = df.drop(columns=["_parsed_dt"])

    stats = {
        "total_raw_rows": int(total_rows),
        "valid_rows": int(len(df)),
        "duplicate_rows_removed": dup_count,
        "invalid_date_rows_dropped": invalid_date_count,
        "missing_kwh_detected": missing_kwh_count,
        "invalid_meter_readings": invalid_meter_count,
        "imputed_rows": imputed_count,
        "unique_consumers": int(df["consumer_id"].nunique()),
        "date_range_start": str(df["reading_date"].min()) if len(df) else None,
        "date_range_end": str(df["reading_date"].max()) if len(df) else None,
        "total_kwh": round(float(df["consumption_kwh"].sum()), 2) if len(df) else 0.0,
        "mean_kwh": round(float(df["consumption_kwh"].mean()), 2) if len(df) else 0.0,
        "median_kwh": round(float(df["consumption_kwh"].median()), 2) if len(df) else 0.0,
        "std_kwh": round(float(df["consumption_kwh"].std(ddof=0)), 2) if len(df) else 0.0,
    }
    logs.append({
        "step": "DB_LOAD",
        "level": "INFO",
        "message": f"Prepared {stats['valid_rows']} clean records across {stats['unique_consumers']} consumers.",
        "details": stats,
    })
    return df, stats, logs

def clamp_outlier_kwh(series: pd.Series, upper_quantile: float = 0.995) -> pd.Series:
    """Cap extreme positive kWh spikes at the specified upper quantile."""
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.dropna().empty:
        return numeric
    cap = float(numeric.quantile(upper_quantile))
    return numeric.clip(lower=0.0, upper=cap)
