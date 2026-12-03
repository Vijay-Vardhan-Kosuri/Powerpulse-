# PowerPulse REST API Documentation

Base URL: `http://127.0.0.1:8000/api/`

All protected endpoints require header:
`Authorization: Bearer <access_token>`

## 1. Authentication & Profile
| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/api/auth/login/` | Public (Rate-limited) | Obtain JWT access & refresh tokens + user RBAC profile |
| POST | `/api/auth/register/` | Public (Rate-limited) | Self-register strictly as `ELECTRICITY_CONSUMER` |
| POST | `/api/auth/refresh/` | Public | Rotate JWT access/refresh token pair |
| POST | `/api/auth/logout/` | Authenticated | Blacklist refresh token & record audit log |
| GET/PATCH | `/api/auth/profile/` | Authenticated | Retrieve or update user profile |
| POST | `/api/auth/change-password/` | Authenticated | Update password with current password verification |
| POST | `/api/auth/forgot-password/` | Public (Rate-limited) | Generate time-limited password reset token |
| POST | `/api/auth/reset-password/` | Public (Rate-limited) | Reset password using valid token |
| GET | `/api/auth/public-organizations/` | Public | List active DISCOM organizations |

## 2. RBAC, Users, Organizations & Audit
| Method | Endpoint | Required Permission | Description |
|---|---|---|---|
| GET/POST/PATCH/DELETE | `/api/users/` | `users.view`, `users.manage` | Manage users within authorized scope |
| POST | `/api/users/{id}/toggle_active/` | `users.manage` | Activate/deactivate user account |
| GET/POST/PATCH | `/api/roles/` | `roles.view`, `roles.manage` | View/manage roles & permission sets |
| GET | `/api/permissions/` | `roles.view` | List all granular system permissions |
| GET/POST/PATCH | `/api/organizations/` | `organizations.view`, `organizations.manage` | Manage DISCOM organizations |
| GET/POST/PATCH | `/api/divisions/` | `service_areas.manage` | Manage operational divisions |
| GET/POST/PATCH | `/api/service-areas/` | `service_areas.manage` | Manage substations & feeders |
| GET | `/api/audit-logs/` | Super Admin only | Query immutable security & action audit trail |

## 3. Consumers, Meters, Consumption & Billing
| Method | Endpoint | Required Permission | Description |
|---|---|---|---|
| GET/POST/PATCH | `/api/consumers/` | `consumers.view_all` / `consumers.view_own` | Scoped consumer registry |
| GET | `/api/consumers/my_profile/` | `consumers.view_own` | Consumer's personal profile & meter |
| GET/POST | `/api/meters/` | `consumers.view_all`, `consumers.manage` | Electricity meter registry |
| GET/POST | `/api/tariffs/` | `billing.view_*`, `billing.manage` | Slab tariff configurations |
| GET/POST | `/api/consumption-records/` | `consumption.view_*`, `consumption.upload_own` | Consumption time-series ledger |
| GET/POST | `/api/meter-readings/` | `inspections.view`, `inspections.submit` | Physical & self meter readings |
| GET | `/api/bills/` | `billing.view_all` / `billing.view_own` | Official bills & estimated predictions |
| POST | `/api/bills/generate_monthly_bill/` | `billing.manage` | Generate slab-based official monthly bill |
| POST | `/api/bills/preview_slab_estimate/` | `billing.predict` | Preview slab charges for a given kWh |

## 4. Datasets & Preprocessing
| Method | Endpoint | Required Permission | Description |
|---|---|---|---|
| GET/POST | `/api/datasets/` | `datasets.view`, `datasets.upload` | List or upload CSV/Excel consumption files |
| GET | `/api/datasets/{id}/preview/` | `datasets.view` | Preview rows, detected columns, validation issues |
| POST | `/api/datasets/{id}/validate_mapping/` | `datasets.upload` | Validate custom column mapping |
| POST | `/api/datasets/{id}/process/` | `datasets.upload` | Preprocess, impute, deduplicate, and load into DB |
| GET | `/api/datasets/{id}/export/` | `datasets.export` | Export cleaned dataset (`?file_format=csv|xlsx`) |

## 5. Dashboards, Analytics, ML, Forecasts, Anomalies, Reports
| Method | Endpoint | Required Permission | Description |
|---|---|---|---|
| GET | `/api/dashboard/summary/` | Authenticated | Dynamic role-specific DB dashboard metrics |
| GET | `/api/analytics/consumption/` | `analytics.view` / `consumption.view_own` | Daily/weekly/monthly/area/category/seasonal/heatmap analytics |
| GET | `/api/analytics/household-comparison/` | `comparison.view_all` / `comparison.view_own` | Staff multi-household comparison or consumer anonymized benchmark |
| GET | `/api/ml/eda/` | `ml.eda` | Descriptive stats, histogram, correlation matrix |
| GET | `/api/ml/models/versions/` | `ml.evaluate` | List trained model versions & metrics |
| POST | `/api/ml/models/activate_version/` | `ml.train` | Promote model version to active production |
| POST | `/api/ml/train-bill-model/` | `ml.train` | Train Linear Regression / Random Forest / XGBoost |
| POST | `/api/ml/predict-bill/` | `billing.predict` | Predict monthly kWh + slab-based bill estimate |
| POST | `/api/ml/forecast-demand/` | `forecast.run` | Run Moving Avg / Exp Smoothing / SARIMA / RF / GB forecast |
| GET | `/api/forecasts/` | `forecast.view` | List persisted demand forecasts |
| POST | `/api/ml/detect-anomalies/` | `anomalies.run` | Run Isolation Forest / LOF / Z-Score anomaly detection |
| GET | `/api/anomalies/` | `anomalies.view` | List flagged consumption anomalies |
| POST | `/api/anomalies/{id}/investigate/` | `anomalies.investigate` | Update anomaly status & optionally assign inspector |
| POST | `/api/ml/cluster-households/` | `ml.clustering` | Run K-Means household consumption clustering |
| GET | `/api/ml/clusters/` | `ml.clustering` / `ml.evaluate` | List household cluster assignments |
| GET/POST | `/api/inspections/` | `inspections.view`, `inspections.submit` | Field meter inspections |
| POST | `/api/inspections/{id}/submit_report/` | `inspections.submit` | Submit inspection findings & escalate if needed |
| GET | `/api/recommendations/` | `recommendations.view` | View energy-saving recommendations |
| POST | `/api/recommendations/refresh/` | `recommendations.view` | Regenerate data-driven recommendations |
| GET | `/api/reports/export/` | `reports.generate` | Export 8 report types in `csv`, `xlsx`, or `pdf` |
| GET/POST | `/api/notifications/` | Authenticated | View and mark notifications as read |
| GET/PATCH | `/api/system-settings/` | Super Admin only | Manage global ML/system parameters |

## 6. Supported ML Algorithms & Evaluation Metrics
- **Bill Prediction**: `LINEAR_REGRESSION`, `RANDOM_FOREST`, `XGBOOST` (evaluated via `MAE`, `RMSE`, `R2`, `MAPE`)
- **Demand Forecasting**: `MOVING_AVERAGE`, `EXPONENTIAL_SMOOTHING`, `SARIMA`, `RANDOM_FOREST`, `GRADIENT_BOOSTING` (`MAE`, `RMSE`, `MAPE`)
- **Anomaly Detection**: `ISOLATION_FOREST`, `LOCAL_OUTLIER_FACTOR`, `STATISTICAL_ZSCORE` (risk tiers `LOW`..`CRITICAL`)
- **Household Clustering**: `KMEANS` (`SILHOUETTE_SCORE` + centroid characterization)

## 7. Report Export Formats & Rate Limits
- Export formats: `csv`, `xlsx` (OpenPyXL), and `pdf` (ReportLab A4 landscape).
- Throttle limits: `anon: 60/minute`, `user: 300/minute`, `auth_sensitive: 15/minute`.
