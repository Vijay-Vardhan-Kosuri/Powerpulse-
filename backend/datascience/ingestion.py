"""Data Ingestion Module: Load CSV and Excel datasets safely."""
from pathlib import Path
import pandas as pd


ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


def load_tabular_file(file_path: str | Path) -> tuple[pd.DataFrame, str]:
    path = Path(file_path)
    ext = path.suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file format '{ext}'. Only CSV and Excel (.xlsx, .xls) are permitted.")

    if ext == ".csv":
        try:
            df = pd.read_csv(path)
        except UnicodeDecodeError:
            df = pd.read_csv(path, encoding="latin-1")
        return df, "CSV"

    df = pd.read_excel(path, engine="openpyxl")
    return df, "XLSX"


def inspect_dataframe(df: pd.DataFrame, preview_rows: int = 20) -> dict:
    preview_df = df.head(preview_rows).copy()
    # Convert NaN/NaT to None for JSON serialization
    preview_records = preview_df.where(pd.notnull(preview_df), None).to_dict(orient="records")
    # Ensure non-JSON types like Timestamp become strings
    cleaned_records = []
    for row in preview_records:
        cleaned_records.append(
            {str(k): (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in row.items()}
        )

    return {
        "total_rows": int(len(df)),
        "total_columns": int(len(df.columns)),
        "columns": [str(c) for c in df.columns],
        "dtypes": {str(c): str(df[c].dtype) for c in df.columns},
        "missing_counts": {str(c): int(df[c].isna().sum()) for c in df.columns},
        "preview": cleaned_records,
    }

def get_file_metadata(file_path: str | Path) -> dict:
    """Return size and format metadata for an uploaded tabular dataset."""
    path = Path(file_path)
    ext = path.suffix.lower()
    return {
        "file_name": path.name,
        "extension": ext,
        "is_supported": ext in ALLOWED_EXTENSIONS,
        "size_bytes": path.stat().st_size if path.exists() else 0,
    }
