# PowerPulse System & Data Science Architecture

## Modular Data Science Layer (`backend/datascience/`)
1. **Ingestion (`ingestion.py`)**: CSV/Excel loading and schema inspection.
2. **Validation (`validation.py`)**: Synonym-based column mapping, quality score, and duplicate/date/kWh checks.
3. **Preprocessing (`preprocessing.py`)**: Mixed date normalization, median imputation, and temporal feature derivation.
4. **EDA & Features (`eda.py`, `feature_engineering.py`)**: Summary distributions, correlations, lag features, and household aggregates.
5. **Models (`bill_prediction.py`, `demand_forecasting.py`, `anomaly_detection.py`, `clustering.py`)**: Decoupled training/inference pipelines persisted via `joblib`.
6. **Advisory (`recommendations.py`)**: Rule-based and peer-benchmark energy efficiency recommendations.
