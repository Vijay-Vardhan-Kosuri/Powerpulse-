"""Data Validation & Configurable Schema Column Mapping."""
import pandas as pd


CANONICAL_FIELDS = [
    "consumer_id",
    "meter_id",
    "date",
    "time",
    "state",
    "district",
    "service_area",
    "consumer_category",
    "household_type",
    "consumption_kwh",
    "electricity_tariff",
    "temperature",
    "humidity",
    "day_of_week",
    "month",
    "year",
]

REQUIRED_CANONICAL_FIELDS = ["consumer_id", "date", "consumption_kwh"]

SYNONYM_MAP = {
    "consumer_id": ["consumer_id", "consumerid", "consumer no", "service_number", "account_id", "cust_id"],
    "meter_id": ["meter_id", "meterid", "meter_no", "meter_number"],
    "date": ["date", "reading_date", "bill_date", "timestamp", "recorded_date"],
    "time": ["time", "reading_time", "hour", "recorded_time"],
    "state": ["state", "region"],
    "district": ["district", "city", "county"],
    "service_area": ["service_area", "area", "feeder", "substation", "zone", "locality"],
    "consumer_category": ["consumer_category", "category", "tariff_category", "customer_type"],
    "household_type": ["household_type", "dwelling_type", "property_type", "house_type"],
    "consumption_kwh": ["consumption_kwh", "electricity_consumption_kwh", "electricity consumption (kwh)", "kwh", "units", "units_consumed", "usage_kwh"],
    "electricity_tariff": ["electricity_tariff", "tariff", "tariff_rate", "rate_per_kwh", "unit_rate"],
    "temperature": ["temperature", "temperature_c", "temp", "temp_c"],
    "humidity": ["humidity", "humidity_pct", "rh"],
    "day_of_week": ["day_of_week", "dayofweek", "weekday"],
    "month": ["month"],
    "year": ["year"],
}


def suggest_column_mapping(columns: list[str]) -> dict[str, str]:
    """Suggest mapping from canonical field -> uploaded column name."""
    lower_lookup = {str(c).strip().lower(): str(c) for c in columns}
    normalized_lookup = {
        str(c).strip().lower().replace(" ", "_").replace("(", "").replace(")", ""): str(c)
        for c in columns
    }
    mapping = {}
    for canonical, aliases in SYNONYM_MAP.items():
        for alias in aliases:
            norm_alias = alias.lower().replace(" ", "_").replace("(", "").replace(")", "")
            if alias.lower() in lower_lookup:
                mapping[canonical] = lower_lookup[alias.lower()]
                break
            if norm_alias in normalized_lookup:
                mapping[canonical] = normalized_lookup[norm_alias]
                break
    return mapping


def apply_column_mapping(df: pd.DataFrame, column_mapping: dict[str, str] | None = None) -> tuple[pd.DataFrame, dict[str, str]]:
    """Rename columns to canonical field names using explicit mapping or auto-detected mapping."""
    mapping = column_mapping or suggest_column_mapping([str(c) for c in df.columns])
    rename_dict = {src: canon for canon, src in mapping.items() if src and src in df.columns}
    mapped_df = df.rename(columns=rename_dict).copy()
    return mapped_df, mapping


def validate_dataset(df: pd.DataFrame, column_mapping: dict[str, str] | None = None) -> dict:
    mapped_df, effective_mapping = apply_column_mapping(df, column_mapping)
    missing_required = [f for f in REQUIRED_CANONICAL_FIELDS if f not in mapped_df.columns]

    report = {
        "is_valid": len(missing_required) == 0,
        "missing_required_fields": missing_required,
        "effective_mapping": effective_mapping,
        "total_rows": int(len(mapped_df)),
        "missing_values_by_field": {},
        "duplicate_rows": 0,
        "invalid_date_rows": 0,
        "invalid_consumption_rows": 0,
        "issues": [],
    }

    if missing_required:
        report["issues"].append(f"Missing required mapped fields: {', '.join(missing_required)}")
        return report

    for col in CANONICAL_FIELDS:
        if col in mapped_df.columns:
            report["missing_values_by_field"][col] = int(mapped_df[col].isna().sum())

    subset_cols = [c for c in ["consumer_id", "meter_id", "date", "time"] if c in mapped_df.columns]
    report["duplicate_rows"] = int(mapped_df.duplicated(subset=subset_cols).sum())

    parsed_dates = pd.to_datetime(mapped_df["date"], errors="coerce", format="mixed")
    report["invalid_date_rows"] = int(parsed_dates.isna().sum())

    kwh = pd.to_numeric(mapped_df["consumption_kwh"], errors="coerce")
    invalid_kwh = kwh.isna() | (kwh < 0) | (kwh > 100000)
    report["invalid_consumption_rows"] = int(invalid_kwh.sum())

    if report["duplicate_rows"] > 0:
        report["issues"].append(f"Detected {report['duplicate_rows']} duplicate records.")
    if report["invalid_date_rows"] > 0:
        report["issues"].append(f"Detected {report['invalid_date_rows']} rows with unparseable dates.")
    if report["invalid_consumption_rows"] > 0:
        report["issues"].append(f"Detected {report['invalid_consumption_rows']} rows with missing or invalid kWh values (<0 or >100,000).")

    report["quality_score"] = compute_dataset_quality_score(report)
    return report


def compute_dataset_quality_score(report: dict) -> float:
    """Compute 0-100 quality score based on completeness, uniqueness, and validity."""
    total = max(1, int(report.get("total_rows", 0)))
    if not report.get("is_valid"):
        return 0.0
    bad = int(report.get("duplicate_rows", 0)) + int(report.get("invalid_date_rows", 0)) + int(report.get("invalid_consumption_rows", 0))
    return round(max(0.0, 100.0 * (1.0 - min(1.0, bad / total))), 2)

def summarize_validation_issues(report: dict) -> str:
    """Format validation report findings into a single-line operational summary."""
    if not report.get("is_valid"):
        return f"Invalid schema: missing {', '.join(report.get('missing_required_fields', []))}"
    return (
        f"Rows={report.get('total_rows', 0)}, Duplicates={report.get('duplicate_rows', 0)}, "
        f"InvalidDates={report.get('invalid_date_rows', 0)}, InvalidKwh={report.get('invalid_consumption_rows', 0)}, "
        f"QualityScore={report.get('quality_score', 100.0)}%"
    )
