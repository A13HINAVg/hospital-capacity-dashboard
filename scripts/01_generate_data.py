"""Generate realistic synthetic hospital operational datasets (raw CSVs).

Outputs to data/raw/:
  - departments.csv
  - doctors.csv
  - patients.csv
  - appointments.csv (~49,994 clean records + minor raw noise for ETL cleaning)
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

TARGET_CLEAN_APPOINTMENTS = 49_994
START_DATE = datetime(2024, 1, 1)
END_DATE = datetime(2025, 12, 31)  # 2 full years (731 days)


def generate_departments() -> pd.DataFrame:
    rows = [
        {"department_id": "DEPT_01", "department_name": "General Medicine", "bed_capacity": 85},
        {"department_id": "DEPT_02", "department_name": "Cardiology", "bed_capacity": 55},
        {"department_id": "DEPT_03", "department_name": "Orthopedics", "bed_capacity": 50},
        {"department_id": "DEPT_04", "department_name": "Pediatrics", "bed_capacity": 60},
        {"department_id": "DEPT_05", "department_name": "Neurology", "bed_capacity": 40},
        {"department_id": "DEPT_06", "department_name": "Dermatology", "bed_capacity": 20},
    ]
    return pd.DataFrame(rows)


def generate_doctors(departments: pd.DataFrame) -> pd.DataFrame:
    first_names = [
        "Aarav", "Ananya", "Vikram", "Priya", "Rohan", "Meera", "Siddharth", "Kavya",
        "Arjun", "Neha", "Karan", "Divya", "Rahul", "Sneha", "Aditya", "Pooja",
        "Nikhil", "Riya", "Varun", "Isha", "Manish", "Shruti", "Deepak", "Nandini",
        "Suresh", "Lakshmi", "Rajesh", "Swati", "Amit", "Tanvi",
    ]
    last_names = [
        "Sharma", "Patel", "Nair", "Iyer", "Reddy", "Kulkarni", "Verma", "Gupta",
        "Mehta", "Joshi", "Rao", "Desai", "Menon", "Bhat", "Kapoor", "Chauhan",
    ]
    dept_doctor_counts = {
        "DEPT_01": 8,
        "DEPT_02": 5,
        "DEPT_03": 5,
        "DEPT_04": 5,
        "DEPT_05": 4,
        "DEPT_06": 3,
    }
    rows = []
    doc_idx = 1
    for dept_id in departments["department_id"]:
        count = dept_doctor_counts[dept_id]
        for _ in range(count):
            fname = first_names[(doc_idx - 1) % len(first_names)]
            lname = last_names[(doc_idx * 3) % len(last_names)]
            rows.append(
                {
                    "doctor_id": f"DOC_{doc_idx:03d}",
                    "doctor_name": f"Dr. {fname} {lname}",
                    "department_id": dept_id,
                }
            )
            doc_idx += 1
    return pd.DataFrame(rows)


def generate_patients(rng: np.random.Generator, n_patients: int = 12_500) -> pd.DataFrame:
    first_names = [
        "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
        "Krishna", "Ishaan", "Ananya", "Diya", "Saanvi", "Aadhya", "Kiara", "Myra",
        "Pari", "Prisha", "Riya", "Ira", "Rohan", "Kabir", "Neha", "Pooja",
        "Sneha", "Amit", "Priya", "Karan", "Meera", "Nikhil",
    ]
    last_names = [
        "Sharma", "Verma", "Patel", "Singh", "Kumar", "Das", "Nair", "Reddy",
        "Gupta", "Joshi", "Rao", "Iyer", "Mehta", "Mishra", "Chopra", "Bansal",
    ]
    patient_ids = [f"PAT_{i:05d}" for i in range(1, n_patients + 1)]
    f_choices = rng.choice(first_names, size=n_patients)
    l_choices = rng.choice(last_names, size=n_patients)
    names = [f"{f} {l}" for f, l in zip(f_choices, l_choices)]

    # Realistic age distribution skewed toward adults and seniors
    ages = np.clip(rng.normal(loc=41, scale=20, size=n_patients).round().astype(int), 1, 95)
    genders = rng.choice(["Female", "Male", "Other"], size=n_patients, p=[0.49, 0.49, 0.02])

    df = pd.DataFrame(
        {
            "patient_id": patient_ids,
            "name": names,
            "age": ages,
            "gender": genders,
        }
    )

    # Inject minor raw data quality noise for the ETL pipeline to clean
    dups = df.sample(n=15, random_state=SEED)
    df_raw = pd.concat([df, dups], ignore_index=True)
    # Introduce a few missing ages and inconsistent gender casing
    null_idx = rng.choice(len(df), size=20, replace=False)
    df_raw.loc[null_idx, "age"] = np.nan
    case_idx = rng.choice(len(df), size=25, replace=False)
    df_raw.loc[case_idx, "gender"] = df_raw.loc[case_idx, "gender"].str.lower()
    return df_raw


def generate_appointments(
    rng: np.random.Generator,
    departments: pd.DataFrame,
    doctors: pd.DataFrame,
    n_clean: int = TARGET_CLEAN_APPOINTMENTS,
    n_patients: int = 12_500,
) -> pd.DataFrame:
    # Build weighted date pool over 2024-01-01 .. 2025-12-31
    total_days = (END_DATE - START_DATE).days + 1
    dates = [START_DATE + timedelta(days=d) for d in range(total_days)]

    # Weekdays much busier than weekends; mild seasonal bump in winter/monsoon months
    weekday_weights = {
        0: 1.30,  # Monday
        1: 1.25,  # Tuesday
        2: 1.20,  # Wednesday
        3: 1.15,  # Thursday
        4: 1.10,  # Friday
        5: 0.45,  # Saturday
        6: 0.22,  # Sunday
    }
    month_weights = {
        1: 1.10, 2: 1.05, 3: 1.00, 4: 0.95, 5: 0.95, 6: 0.98,
        7: 1.08, 8: 1.12, 9: 1.06, 10: 1.02, 11: 1.08, 12: 1.12,
    }
    date_probs = np.array(
        [weekday_weights[d.weekday()] * month_weights[d.month] for d in dates], dtype=float
    )
    date_probs /= date_probs.sum()

    # Mornings (8-12) busier than afternoons (13-16) and evenings (17-20)
    hours = np.array([8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20])
    hour_probs = np.array(
        [0.09, 0.16, 0.18, 0.15, 0.10, 0.06, 0.07, 0.06, 0.05, 0.03, 0.025, 0.015, 0.01],
        dtype=float,
    )
    hour_probs /= hour_probs.sum()

    # Department weights reflecting typical outpatient volume
    dept_ids = departments["department_id"].tolist()
    dept_weights = np.array([0.28, 0.17, 0.16, 0.17, 0.12, 0.10], dtype=float)
    dept_weights /= dept_weights.sum()

    docs_by_dept = doctors.groupby("department_id")["doctor_id"].apply(list).to_dict()

    chosen_day_idx = rng.choice(len(dates), size=n_clean, p=date_probs)
    chosen_hours = rng.choice(hours, size=n_clean, p=hour_probs)
    chosen_mins = rng.choice([0, 10, 15, 20, 30, 40, 45, 50], size=n_clean)
    chosen_depts = rng.choice(dept_ids, size=n_clean, p=dept_weights)
    chosen_patients = [f"PAT_{p:05d}" for p in rng.integers(1, n_patients + 1, size=n_clean)]

    chosen_doctors = [
        docs_by_dept[d][int(rng.integers(0, len(docs_by_dept[d])))] for d in chosen_depts
    ]

    # Status distribution: Completed / No-Show / Cancelled / Scheduled
    statuses = rng.choice(
        ["Completed", "No-Show", "Cancelled", "Scheduled"],
        size=n_clean,
        p=[0.74, 0.12, 0.10, 0.04],
    )

    # Wait time (minutes): higher in busy departments and morning rush hours
    dept_base_wait = {
        "DEPT_01": 24.0,
        "DEPT_02": 32.0,
        "DEPT_03": 28.0,
        "DEPT_04": 22.0,
        "DEPT_05": 35.0,
        "DEPT_06": 16.0,
    }
    appt_datetimes = []
    wait_times = []
    for i in range(n_clean):
        dt = dates[chosen_day_idx[i]].replace(hour=int(chosen_hours[i]), minute=int(chosen_mins[i]))
        appt_datetimes.append(dt.strftime("%Y-%m-%d %H:%M:%S"))
        if statuses[i] == "Completed":
            base = dept_base_wait[chosen_depts[i]]
            rush_extra = 8.0 if 9 <= chosen_hours[i] <= 11 else 0.0
            wkday_extra = 4.0 if dt.weekday() < 5 else -3.0
            val = max(0.0, float(rng.gamma(shape=2.5, scale=(base + rush_extra + wkday_extra) / 2.5)))
            wait_times.append(round(val, 1))
        else:
            wait_times.append(np.nan)

    df = pd.DataFrame(
        {
            "appointment_id": [f"APT_{i:06d}" for i in range(1, n_clean + 1)],
            "patient_id": chosen_patients,
            "doctor_id": chosen_doctors,
            "department_id": chosen_depts,
            "appointment_date": appt_datetimes,
            "status": statuses,
            "wait_time_minutes": wait_times,
        }
    )

    # Inject raw anomalies (duplicates + unparseable/null rows) so ETL cleaning is exercised
    dup_rows = df.sample(n=42, random_state=SEED).copy()
    bad_rows = pd.DataFrame(
        [
            {
                "appointment_id": f"APT_BAD_{i:03d}",
                "patient_id": None if i % 2 == 0 else "PAT_00001",
                "doctor_id": "DOC_001",
                "department_id": "DEPT_01",
                "appointment_date": "invalid-date" if i % 2 == 1 else None,
                "status": "Completed",
                "wait_time_minutes": 15.0,
            }
            for i in range(1, 15)
        ]
    )

    df_raw = pd.concat([df, dup_rows, bad_rows], ignore_index=True)
    # Shuffle deterministically
    df_raw = df_raw.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    return df_raw


def main() -> None:
    random.seed(SEED)
    rng = np.random.default_rng(SEED)
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    departments = generate_departments()
    doctors = generate_doctors(departments)
    patients = generate_patients(rng)
    appointments = generate_appointments(rng, departments, doctors)

    departments.to_csv(RAW_DIR / "departments.csv", index=False)
    doctors.to_csv(RAW_DIR / "doctors.csv", index=False)
    patients.to_csv(RAW_DIR / "patients.csv", index=False)
    appointments.to_csv(RAW_DIR / "appointments.csv", index=False)

    print(f"Generated raw CSVs in {RAW_DIR}:")
    print(f"  departments.csv : {len(departments):,} rows")
    print(f"  doctors.csv     : {len(doctors):,} rows")
    print(f"  patients.csv    : {len(patients):,} rows")
    print(f"  appointments.csv: {len(appointments):,} rows")


if __name__ == "__main__":
    main()
