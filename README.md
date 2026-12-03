# PowerPulse — Electricity Consumption & Power Demand Intelligence System

**PowerPulse** is a full-stack, database-driven Electricity Distribution & Consumer Intelligence Platform combining **Django REST Framework**, **JWT RBAC**, **MySQL**, **React + Vite + Tailwind CSS + Recharts**, and a modular **Data Science / Machine Learning** layer (**Scikit-learn, XGBoost, Statsmodels, Pandas, NumPy**).

## Key Capabilities

1. **7-Role RBAC & Strict Data Isolation**
   - `SUPER_ADMIN` (CLI/env bootstrapped only; no public registration)
   - `DISCOM_ADMIN` (scoped to assigned distribution organization)
   - `DATA_SCIENTIST` (datasets, EDA, feature engineering, model training/evaluation)
   - `ELECTRICAL_ENGINEER` (grid load monitoring, peak demand forecasts, high-risk areas)
   - `BILLING_OFFICER` (official billing, slab estimation, bill variation audits)
   - `FIELD_INSPECTOR` (assigned area meter readings, anomaly verification, escalations)
   - `ELECTRICITY_CONSUMER` (strictly isolated personal usage, bill estimates, anonymized benchmarks, recommendations)

2. **Modular Data Science & ML Layer (`backend/datascience/`)**
   - **Ingestion & Validation**: CSV/Excel ingestion with configurable column mapping, duplicate detection, mixed date parsing, and invalid meter reading checks.
   - **Preprocessing & EDA**: Consumer median imputation, temporal feature extraction, descriptive statistics, histograms, and correlation matrices.
   - **Bill Prediction**: Linear Regression, Random Forest Regressor, and XGBoost Regressor integrated with configurable slab tariffs (`OFFICIAL_UTILITY_BILL` vs `ESTIMATED_PREDICTION`).
   - **Power Demand Forecasting**: Moving Average, Exponential Smoothing (Holt-Winters), SARIMA, Random Forest, and Gradient Boosting with MAE, RMSE, and MAPE evaluation.
   - **Anomaly Detection**: Isolation Forest, Local Outlier Factor (LOF), and Statistical Z-Score thresholds classifying risk (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) as verification indicators rather than theft assumptions.
   - **Household Clustering**: K-Means clustering with Silhouette Score evaluation and centroid-driven cluster characterization.
   - **Energy-Saving Recommendation Engine**: Data-driven advisories with clearly labeled estimated potential savings.

## Directory Structure

```text
powerpulse/
├── backend/
│   ├── accounts/           # Users, Roles, Permissions, Organizations, Divisions, Service Areas, AuditLog
│   ├── consumers/          # Consumers, Meters, Tariffs, ConsumptionRecords, MeterReadings, BillingRecords
│   ├── datasets/           # DatasetUpload, DataProcessingLog, CSV/XLSX ingestion & export
│   ├── analytics_ml/       # Dashboards, Analytics, ML Models/Versions, Forecasts, Anomalies, Clustering, Reports
│   ├── datascience/        # Pure modular DS/ML pipelines decoupled from HTTP views
│   ├── powerpulse_config/  # Django settings, JWT, CORS, throttling, exception handling
│   └── tests/              # Automated pytest suite
├── frontend/               # React + Vite + Tailwind CSS + Recharts + Lucide React
├── database/               # MySQL setup script (setup_mysql.sql)
├── datasets/               # Synthetic/demo CSV & Excel sample datasets
└── docs/                   # API Documentation
```

## Installation & Setup

### 1. MySQL Database Setup
Ensure MySQL 8.0+ is running, then initialize the database and user:
```sql
mysql -u root -p < database/setup_mysql.sql
```
Copy `backend/.env.example` to `backend/.env` and set `DB_ENGINE=mysql` with your MySQL credentials (for isolated local testing without MySQL credentials, `DB_ENGINE=sqlite` is also supported).

### 2. Backend Setup
```bash
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py bootstrap_powerpulse --with-demo-data
python manage.py runserver 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### 4. Running Automated Tests
```bash
cd backend
pytest -v
```
