# Hospital Capacity & Appointment Bottleneck Dashboard

Streamlit + Plotly operational analytics dashboard over the synthetic hospital SQLite warehouse (`49,994` clean appointments across 2 years, 6 departments, 30 doctors, and 12,500 patients).

## Project layout

```text
app.py
requirements.txt
scripts/01_generate_data.py
scripts/02_etl_pipeline.py
data/raw/departments.csv
data/raw/doctors.csv
data/raw/patients.csv
data/raw/appointments.csv
data/processed/hospital_warehouse.db
data/processed/pipeline_summary.json
```

## Run

```powershell
C:\Users\shree\venv312\Scripts\activate
pip install -r requirements.txt
python scripts/01_generate_data.py
python scripts/02_etl_pipeline.py
streamlit run app.py
```

(Or create a new virtual environment with `python -m venv venv312` first if `C:\Users\shree\venv312` is not present.)

To use a different database: `set HOSPITAL_DB=C:\path\to\hospital_warehouse.db`

## Features

- **Top Command Banner:** Displays active data date range, last ETL pipeline run time (`pipeline_summary.json`), warehouse source, and active record counts.
- **KPI Strip:** Appointments, unique patients, completed rate, no-show / cancelled rate, and Capacity Load vs `bed_capacity` (automatically flagging departments above 90% load in red).
- **Sidebar Filters:** Date range, department, appointment status, patient age group (`0-17`, `18-35`, `36-55`, `56+`), and patient gender.
- **Overview Tab:** Auto-computed operational insight strip, monthly appointment volume trend, department volume breakdown, status donut chart, department Capacity Load % vs 90% threshold, and no-show rate by department and by hour of day.
- **Capacity & Load Tab:** Weekday × hour appointment heatmap, Wait Time Analysis (`wait_time_minutes` by department and by weekday), daily load vs `bed_capacity` table with `>90%` red row highlighting, and Doctor Workload table (appointments, avg wait, no-show rate).
- **Explore Tables & Pipeline Tabs:** Browse any warehouse table, export filtered appointments to CSV, and view ETL cleaning stats alongside `pipeline_summary.json`.

If the database is missing, the app shows setup instructions instead of crashing.
