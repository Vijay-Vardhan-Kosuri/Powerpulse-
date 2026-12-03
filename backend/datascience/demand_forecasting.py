"""Time-Series Power Demand Forecasting Pipeline."""
from datetime import timedelta
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .feature_engineering import InsufficientDataError, build_daily_demand_series
from .model_persistence import save_model_artifact


FORECAST_ALGORITHMS = [
    "MOVING_AVERAGE",
    "EXPONENTIAL_SMOOTHING",
    "SARIMA",
    "RANDOM_FOREST",
    "GRADIENT_BOOSTING",
]


def _compute_mape(y_true: np.ndarray, y_pred: np.ndarray) -> float | None:
    mask = np.abs(y_true) > 1e-6
    if not np.any(mask):
        return None
    return round(float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0), 3)


def run_demand_forecast(
    records_df: pd.DataFrame,
    algorithm: str = "GRADIENT_BOOSTING",
    horizon_days: int = 7,
    version_tag: str = "v1.0.0",
) -> dict:
    """
    Train/evaluate time-series demand forecasting model on available daily grid demand
    and generate multi-step demand forecasts with confidence intervals & peak hours analysis.
    """
    daily = build_daily_demand_series(records_df)
    n_days = len(daily)
    if n_days < 14:
        raise InsufficientDataError(
            f"Insufficient time-series history ({n_days} days). At least 14 days of consumption data "
            "are required to produce reliable demand forecasts."
        )

    horizon_days = max(1, min(int(horizon_days), max(30, n_days // 2)))
    val_size = min(7, max(3, n_days // 5))
    train_df = daily.iloc[:-val_size].copy()
    val_df = daily.iloc[-val_size:].copy()

    y_train = train_df["total_demand_kwh"].to_numpy(dtype=float)
    y_val = val_df["total_demand_kwh"].to_numpy(dtype=float)
    algo = algorithm.upper()

    feature_cols = ["day_of_week", "is_weekend", "month", "day_of_year", "lag_1", "lag_7", "rolling_7", "avg_temp_c"]
    artifact_path = ""

    if algo == "MOVING_AVERAGE":
        window = min(7, len(y_train))
        val_preds = np.full(val_size, float(np.mean(y_train[-window:])))
        full_series = daily["total_demand_kwh"].to_numpy(dtype=float)
        base_ma = float(np.mean(full_series[-window:]))
        # Add mild weekday factor learned from history
        dow_means = daily.groupby("day_of_week")["total_demand_kwh"].mean()
        overall_mean = float(daily["total_demand_kwh"].mean()) or 1.0
        future_preds = []
        last_date = daily["reading_date"].iloc[-1]
        for step in range(1, horizon_days + 1):
            d = last_date + timedelta(days=step)
            factor = float(dow_means.get(d.dayofweek, overall_mean) / overall_mean)
            future_preds.append(round(max(0.0, base_ma * factor), 2))

    elif algo == "EXPONENTIAL_SMOOTHING":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            seasonal_periods = 7 if len(y_train) >= 14 else None
            model_val = ExponentialSmoothing(
                y_train,
                trend="add",
                seasonal="add" if seasonal_periods else None,
                seasonal_periods=seasonal_periods,
            ).fit(optimized=True)
            val_preds = np.maximum(0.0, model_val.forecast(val_size))

            full_y = daily["total_demand_kwh"].to_numpy(dtype=float)
            model_full = ExponentialSmoothing(
                full_y,
                trend="add",
                seasonal="add" if len(full_y) >= 14 else None,
                seasonal_periods=7 if len(full_y) >= 14 else None,
            ).fit(optimized=True)
            future_preds = [round(float(max(0.0, v)), 2) for v in model_full.forecast(horizon_days)]

    elif algo == "SARIMA":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            seasonal_order = (1, 0, 1, 7) if len(y_train) >= 21 else (0, 0, 0, 0)
            model_val = SARIMAX(
                y_train, order=(1, 1, 1), seasonal_order=seasonal_order,
                enforce_stationarity=False, enforce_invertibility=False,
            ).fit(disp=False)
            val_preds = np.maximum(0.0, model_val.forecast(steps=val_size))

            full_y = daily["total_demand_kwh"].to_numpy(dtype=float)
            model_full = SARIMAX(
                full_y,
                order=(1, 1, 1),
                seasonal_order=(1, 0, 1, 7) if len(full_y) >= 21 else (0, 0, 0, 0),
                enforce_stationarity=False,
                enforce_invertibility=False,
            ).fit(disp=False)
            future_preds = [round(float(max(0.0, v)), 2) for v in model_full.forecast(steps=horizon_days)]

    else:
        if algo == "RANDOM_FOREST":
            reg = RandomForestRegressor(n_estimators=140, max_depth=8, random_state=42)
        else:
            algo = "GRADIENT_BOOSTING"
            reg = GradientBoostingRegressor(n_estimators=140, max_depth=4, learning_rate=0.07, random_state=42)

        reg.fit(train_df[feature_cols], y_train)
        val_preds = np.maximum(0.0, reg.predict(val_df[feature_cols]))

        # Refit on full series for iterative forecasting
        reg.fit(daily[feature_cols], daily["total_demand_kwh"].to_numpy(dtype=float))
        artifact_path = save_model_artifact(
            {"model": reg, "feature_columns": feature_cols, "algorithm": algo},
            f"demand_forecast_{algo.lower()}_{version_tag}.joblib",
        )

        history = list(daily["total_demand_kwh"].to_numpy(dtype=float))
        last_date = daily["reading_date"].iloc[-1]
        avg_temp = float(daily["avg_temp_c"].tail(7).mean())
        future_preds = []
        for step in range(1, horizon_days + 1):
            d = last_date + timedelta(days=step)
            lag_1 = history[-1]
            lag_7 = history[-7] if len(history) >= 7 else lag_1
            roll_7 = float(np.mean(history[-7:]))
            row = pd.DataFrame([{
                "day_of_week": d.dayofweek,
                "is_weekend": int(d.dayofweek >= 5),
                "month": d.month,
                "day_of_year": d.dayofyear,
                "lag_1": lag_1,
                "lag_7": lag_7,
                "rolling_7": roll_7,
                "avg_temp_c": avg_temp,
            }])
            p = float(max(0.0, reg.predict(row)[0]))
            future_preds.append(round(p, 2))
            history.append(p)

    mae = round(float(mean_absolute_error(y_val, val_preds)), 3)
    rmse = round(float(np.sqrt(mean_squared_error(y_val, val_preds))), 3)
    mape = _compute_mape(y_val, val_preds)

    std_err = max(rmse, float(np.std(y_train)) * 0.08)
    last_date = daily["reading_date"].iloc[-1]
    forecast_series = []
    for step, pred_val in enumerate(future_preds, start=1):
        f_date = (last_date + timedelta(days=step)).date()
        forecast_series.append({
            "forecast_date": str(f_date),
            "predicted_demand_kwh": pred_val,
            "lower_bound_kwh": round(max(0.0, pred_val - 1.28 * std_err), 2),
            "upper_bound_kwh": round(pred_val + 1.28 * std_err, 2),
        })

    # Validation series for Actual vs Predicted chart
    validation_comparison = [
        {
            "date": str(row["reading_date"].date()),
            "actual_kwh": round(float(row["total_demand_kwh"]), 2),
            "predicted_kwh": round(float(pred), 2),
        }
        for (_, row), pred in zip(val_df.iterrows(), val_preds)
    ]

    # Peak hours analysis ONLY if hourly timestamps exist in dataset
    peak_hours_summary = []
    has_hourly_data = False
    if "reading_time" in records_df.columns and records_df["reading_time"].notna().any():
        t_df = records_df[records_df["reading_time"].notna()].copy()
        t_df["hour"] = pd.to_datetime(t_df["reading_time"].astype(str), format="mixed", errors="coerce").dt.hour
        t_df = t_df[t_df["hour"].notna()]
        if t_df["hour"].nunique() >= 4:
            has_hourly_data = True
            hr_grp = t_df.groupby("hour", as_index=False)["consumption_kwh"].mean().sort_values("hour")
            peak_hours_summary = [
                {"hour": int(r["hour"]), "avg_kwh": round(float(r["consumption_kwh"]), 2)}
                for _, r in hr_grp.iterrows()
            ]

    peak_forecast_day = max(forecast_series, key=lambda x: x["predicted_demand_kwh"])
    metrics = {"MAE": mae, "RMSE": rmse}
    if mape is not None:
        metrics["MAPE"] = mape

    return {
        "algorithm": algo,
        "artifact_path": artifact_path,
        "history_days": int(n_days),
        "horizon_days": int(horizon_days),
        "frequency_note": (
            "Hourly + daily granularity available." if has_hourly_data
            else "Dataset provides daily timestamps; forecast generated at daily resolution."
        ),
        "metrics": metrics,
        "validation_comparison": validation_comparison,
        "forecast_series": forecast_series,
        "peak_demand_forecast": peak_forecast_day,
        "peak_hours_summary": peak_hours_summary,
    }

def get_supported_forecast_models() -> list[str]:
    """Return supported demand forecasting model identifiers."""
    return list(FORECAST_ALGORITHMS)
