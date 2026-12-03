"""Monthly Electricity Consumption & Bill Prediction Pipeline."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

try:
    from xgboost import XGBRegressor
    HAS_XGBOOST = True
except ImportError:
    HAS_XGBOOST = False

from .feature_engineering import InsufficientDataError, build_monthly_bill_features
from .model_persistence import load_model_artifact, save_model_artifact


SUPPORTED_ALGORITHMS = {
    "LINEAR_REGRESSION": "Linear Regression",
    "RANDOM_FOREST": "Random Forest Regressor",
    "XGBOOST": "XGBoost Regressor",
}


def _compute_mape(y_true: np.ndarray, y_pred: np.ndarray) -> float | None:
    mask = np.abs(y_true) > 1e-6
    if not np.any(mask):
        return None
    return round(float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0), 3)


def train_bill_prediction_model(
    records_df: pd.DataFrame,
    algorithm: str = "RANDOM_FOREST",
    version_tag: str = "v1.0.0",
) -> dict:
    monthly_df, feature_cols = build_monthly_bill_features(records_df)
    if len(monthly_df) < 12:
        raise InsufficientDataError(
            f"Insufficient consumer-month records ({len(monthly_df)}) for reliable bill prediction training. "
            "At least 12 consumer-month samples are required."
        )

    X = monthly_df[feature_cols].astype(float)
    y = monthly_df["monthly_kwh"].astype(float)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    algo = algorithm.upper()
    if algo == "XGBOOST" and not HAS_XGBOOST:
        algo = "RANDOM_FOREST"

    if algo == "LINEAR_REGRESSION":
        model = LinearRegression()
        model.fit(X_train_scaled, y_train)
        y_pred = model.predict(X_test_scaled)
        raw_importances = np.abs(model.coef_)
        uses_scaler = True
    elif algo == "XGBOOST":
        model = XGBRegressor(
            n_estimators=140,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.9,
            random_state=42,
        )
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)
        raw_importances = model.feature_importances_
        uses_scaler = False
    else:
        algo = "RANDOM_FOREST"
        model = RandomForestRegressor(n_estimators=150, max_depth=10, random_state=42)
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)
        raw_importances = model.feature_importances_
        uses_scaler = False

    y_pred = np.maximum(0.0, y_pred)
    mae = round(float(mean_absolute_error(y_test, y_pred)), 3)
    rmse = round(float(np.sqrt(mean_squared_error(y_test, y_pred))), 3)
    r2 = round(float(r2_score(y_test, y_pred)), 4)
    mape = _compute_mape(y_test.to_numpy(), y_pred)

    imp_sum = float(np.sum(raw_importances)) or 1.0
    feature_importance = sorted(
        [
            {"feature": col, "importance": round(float(val / imp_sum), 4)}
            for col, val in zip(feature_cols, raw_importances)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    artifact = {
        "model": model,
        "scaler": scaler if uses_scaler else None,
        "uses_scaler": uses_scaler,
        "feature_columns": feature_cols,
        "algorithm": algo,
    }
    artifact_path = save_model_artifact(artifact, f"bill_pred_{algo.lower()}_{version_tag}.joblib")

    metrics = {"MAE": mae, "RMSE": rmse, "R2": r2}
    if mape is not None:
        metrics["MAPE"] = mape

    return {
        "algorithm": algo,
        "artifact_path": artifact_path,
        "feature_columns": feature_cols,
        "feature_importance": feature_importance,
        "training_sample_count": int(len(monthly_df)),
        "test_sample_count": int(len(y_test)),
        "metrics": metrics,
        "hyperparameters": model.get_params() if hasattr(model, "get_params") else {},
    }


def predict_monthly_consumption(artifact_path: str, feature_payload: dict) -> float:
    artifact = load_model_artifact(artifact_path)
    feature_cols = artifact["feature_columns"]
    row = pd.DataFrame([{col: float(feature_payload.get(col, 0.0)) for col in feature_cols}])
    if artifact.get("uses_scaler") and artifact.get("scaler") is not None:
        X_in = artifact["scaler"].transform(row)
    else:
        X_in = row
    pred = float(artifact["model"].predict(X_in)[0])
    return round(max(0.0, pred), 2)

def get_supported_bill_algorithms() -> list[dict]:
    """Return available regression algorithms for monthly consumption prediction."""
    return [
        {"code": k, "label": v, "available": (True if k != "XGBOOST" else HAS_XGBOOST)}
        for k, v in SUPPORTED_ALGORITHMS.items()
    ]
