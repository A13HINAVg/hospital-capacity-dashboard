"""ETL pipeline: Extract raw CSVs, clean/validate data, Load SQLite warehouse.

Reads from data/raw/ and writes:
  - data/processed/hospital_warehouse.db
      (dim_department, dim_doctor, dim_patient, fact_appointments)
  - data/processed/pipeline_summary.json
"""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
DB_PATH = PROCESSED_DIR / "hospital_warehouse.db"
SUMMARY_PATH = PROCESSED_DIR / "pipeline_summary.json"


def clean_departments(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    raw_count = len(df)
    clean = df.dropna(subset=["department_id", "department_name"]).copy()
    clean["department_id"] = clean["department_id"].astype(str).str.strip()
    clean["department_name"] = clean["department_name"].astype(str).str.strip()
    clean["bed_capacity"] = pd.to_numeric(clean["bed_capacity"], errors="coerce").fillna(0).astype(int)
    clean = clean.drop_duplicates(subset=["department_id"], keep="first").reset_index(drop=True)
    return clean, {"raw_rows": raw_count, "clean_rows": len(clean), "rows_removed": raw_count - len(clean)}


def clean_doctors(df: pd.DataFrame, valid_depts: set[str]) -> tuple[pd.DataFrame, dict]:
    raw_count = len(df)
    clean = df.dropna(subset=["doctor_id", "doctor_name", "department_id"]).copy()
    clean["doctor_id"] = clean["doctor_id"].astype(str).str.strip()
    clean["doctor_name"] = clean["doctor_name"].astype(str).str.strip()
    clean["department_id"] = clean["department_id"].astype(str).str.strip()
    clean = clean[clean["department_id"].isin(valid_depts)]
    clean = clean.drop_duplicates(subset=["doctor_id"], keep="first").reset_index(drop=True)
    return clean, {"raw_rows": raw_count, "clean_rows": len(clean), "rows_removed": raw_count - len(clean)}


def clean_patients(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    raw_count = len(df)
    clean = df.dropna(subset=["patient_id"]).copy()
    clean["patient_id"] = clean["patient_id"].astype(str).str.strip()
    clean = clean.drop_duplicates(subset=["patient_id"], keep="first")

    clean["name"] = clean["name"].fillna("Unknown").astype(str).str.strip()
    ages = pd.to_numeric(clean["age"], errors="coerce")
    median_age = int(round(ages.median())) if ages.notna().any() else 35
    null_ages_fixed = int(ages.isna().sum())
    clean["age"] = ages.fillna(median_age).clip(lower=0, upper=120).astype(int)

    clean["gender"] = (
        clean["gender"]
        .fillna("Other")
        .astype(str)
        .str.strip()
        .str.title()
        .replace({"M": "Male", "F": "Female"})
    )
    clean = clean.reset_index(drop=True)
    return clean, {
        "raw_rows": raw_count,
        "clean_rows": len(clean),
        "rows_removed": raw_count - len(clean),
        "null_ages_imputed": null_ages_fixed,
    }


def clean_appointments(
    df: pd.DataFrame,
    valid_patients: set[str],
    valid_doctors: set[str],
    valid_depts: set[str],
) -> tuple[pd.DataFrame, dict]:
    raw_count = len(df)
    clean = df.dropna(
        subset=["appointment_id", "patient_id", "doctor_id", "department_id", "appointment_date", "status"]
    ).copy()

    for col in ("appointment_id", "patient_id", "doctor_id", "department_id", "status"):
        clean[col] = clean[col].astype(str).str.strip()

    clean = clean.drop_duplicates(subset=["appointment_id"], keep="first")

    # Parse appointment_date cleanly and drop invalid timestamps
    parsed_dt = pd.to_datetime(clean["appointment_date"], errors="coerce")
    clean = clean[parsed_dt.notna()].copy()
    clean["appointment_date"] = parsed_dt[parsed_dt.notna()].dt.strftime("%Y-%m-%d %H:%M:%S")

    # Enforce referential integrity
    clean = clean[
        clean["patient_id"].isin(valid_patients)
        & clean["doctor_id"].isin(valid_doctors)
        & clean["department_id"].isin(valid_depts)
    ]

    # Standardize status and numeric wait_time_minutes
    valid_statuses = {"Completed", "No-Show", "Cancelled", "Scheduled"}
    clean = clean[clean["status"].isin(valid_statuses)]
    clean["wait_time_minutes"] = pd.to_numeric(clean["wait_time_minutes"], errors="coerce")
    clean.loc[clean["wait_time_minutes"] < 0, "wait_time_minutes"] = 0.0
    clean = clean.sort_values("appointment_date").reset_index(drop=True)

    return clean, {"raw_rows": raw_count, "clean_rows": len(clean), "rows_removed": raw_count - len(clean)}


def main() -> None:
    t0 = time.perf_counter()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    raw_depts = pd.read_csv(RAW_DIR / "departments.csv")
    raw_docs = pd.read_csv(RAW_DIR / "doctors.csv")
    raw_pats = pd.read_csv(RAW_DIR / "patients.csv")
    raw_appts = pd.read_csv(RAW_DIR / "appointments.csv")

    dim_department, dept_stats = clean_departments(raw_depts)
    valid_depts = set(dim_department["department_id"])

    dim_doctor, doc_stats = clean_doctors(raw_docs, valid_depts)
    valid_doctors = set(dim_doctor["doctor_id"])

    dim_patient, pat_stats = clean_patients(raw_pats)
    valid_patients = set(dim_patient["patient_id"])

    fact_appointments, appt_stats = clean_appointments(
        raw_appts, valid_patients, valid_doctors, valid_depts
    )

    if DB_PATH.exists():
        DB_PATH.unlink()

    with sqlite3.connect(DB_PATH) as conn:
        dim_department.to_sql("dim_department", conn, if_exists="replace", index=False)
        dim_doctor.to_sql("dim_doctor", conn, if_exists="replace", index=False)
        dim_patient.to_sql("dim_patient", conn, if_exists="replace", index=False)
        fact_appointments.to_sql("fact_appointments", conn, if_exists="replace", index=False)

        conn.execute("CREATE INDEX idx_appt_date ON fact_appointments(appointment_date)")
        conn.execute("CREATE INDEX idx_appt_dept ON fact_appointments(department_id)")
        conn.execute("CREATE INDEX idx_appt_status ON fact_appointments(status)")
        conn.commit()

    elapsed = round(time.perf_counter() - t0, 3)
    table_stats = {
        "dim_department": dept_stats,
        "dim_doctor": doc_stats,
        "dim_patient": pat_stats,
        "fact_appointments": appt_stats,
    }
    summary = {
        "pipeline_run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "run_time_seconds": elapsed,
        "database_path": str(DB_PATH.relative_to(BASE_DIR)).replace("\\", "/"),
        "table_row_counts": {k: v["clean_rows"] for k, v in table_stats.items()},
        "rows_removed_during_cleaning": {k: v["rows_removed"] for k, v in table_stats.items()},
        "total_rows_removed": sum(v["rows_removed"] for v in table_stats.values()),
        "details": table_stats,
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"ETL completed in {elapsed}s -> {DB_PATH}")
    for tbl, st_dict in table_stats.items():
        print(f"  {tbl}: {st_dict['clean_rows']:,} rows (removed {st_dict['rows_removed']:,})")


if __name__ == "__main__":
    main()
