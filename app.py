import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---- Config: change only this if the DB moves ----
BASE_DIR = Path(__file__).parent
DB_PATH = Path(os.environ.get("HOSPITAL_DB", BASE_DIR / "data" / "processed" / "hospital_warehouse.db"))
SUMMARY_PATH = DB_PATH.parent / "pipeline_summary.json"

st.set_page_config(
    page_title="PulseGrid · Hospital Capacity & Operations",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---- Design System Tokens ----
PALETTE = {
    "bg": "#F4F7FA",
    "surface": "#FFFFFF",
    "border": "#E2E8F0",
    "ink": "#0F172A",
    "muted": "#64748B",
    "teal": "#0D9488",
    "teal_dark": "#0F766E",
    "teal_soft": "#CCFBF1",
    "indigo": "#4F46E5",
    "sky": "#0284C7",
    "amber": "#D97706",
    "coral": "#E11D48",
    "emerald": "#059669",
}

WEEKDAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
AGE_GROUP_ORDER = ["0-17", "18-35", "36-55", "56+", "Unknown"]


def inject_custom_css() -> None:
    """Inject bespoke PulseGrid architectural healthcare UI CSS."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }

        /* Subtle architectural dot-grid canvas with soft aurora glow */
        .stApp {
            background-color: #F3F6FA;
            background-image:
                radial-gradient(at 88% 4%, rgba(13, 148, 136, 0.08) 0px, transparent 42%),
                radial-gradient(at 10% 15%, rgba(79, 70, 229, 0.06) 0px, transparent 38%),
                radial-gradient(#CBD5E1 0.85px, transparent 0.85px);
            background-size: 100% 100%, 100% 100%, 24px 24px;
            color: #0F172A;
        }

        /* Sidebar Styling + Custom Teal Multiselect Chips */
        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
            border-right: 1px solid #E2E8F0;
        }
        .sidebar-brand {
            background: linear-gradient(135deg, #0F172A 0%, #134E4A 100%);
            color: #FFFFFF;
            border-radius: 14px;
            padding: 0.9rem 1rem;
            margin-bottom: 1rem;
            box-shadow: 0 8px 20px -10px rgba(15, 23, 42, 0.45);
        }
        .sidebar-brand-title {
            font-size: 0.95rem;
            font-weight: 800;
            letter-spacing: -0.01em;
            display: flex;
            align-items: center;
            gap: 0.45rem;
        }
        .sidebar-brand-sub {
            font-size: 0.73rem;
            color: #99F6E4;
            margin-top: 0.2rem;
            font-family: 'JetBrains Mono', monospace;
        }
        .sidebar-section-label {
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.1em;
            text-transform: uppercase;
            color: #0F766E;
            margin: 0.95rem 0 0.4rem 0;
            padding-bottom: 0.25rem;
            border-bottom: 1px dashed #CBD5E1;
        }
        section[data-testid="stSidebar"] span[data-baseweb="tag"] {
            background-color: #0F766E !important;
            color: #FFFFFF !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            font-size: 0.76rem !important;
        }
        section[data-testid="stSidebar"] span[data-baseweb="tag"] svg {
            fill: #CCFBF1 !important;
        }

        /* Hero Command Banner with Animated Pulse Motif */
        .hero-banner {
            background: linear-gradient(125deg, #090E1A 0%, #0F2937 46%, #0F766E 100%);
            border-radius: 22px;
            padding: 1.55rem 1.85rem;
            color: #FFFFFF;
            box-shadow: 0 20px 42px -18px rgba(15, 23, 42, 0.48);
            margin-bottom: 1.2rem;
            position: relative;
            overflow: hidden;
            border: 1px solid rgba(255, 255, 255, 0.1);
        }
        .hero-grid-overlay {
            position: absolute;
            inset: 0;
            background-image: linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
                              linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
            background-size: 28px 28px;
            pointer-events: none;
        }
        .hero-ecg {
            position: absolute;
            right: 22px;
            top: 16px;
            width: 220px;
            height: 60px;
            opacity: 0.32;
            pointer-events: none;
        }
        .hero-top-row {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
            position: relative;
            z-index: 1;
        }
        .hero-eyebrow {
            font-size: 0.73rem;
            font-weight: 700;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            color: #5EEAD4;
        }
        .status-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            background: rgba(16, 185, 129, 0.16);
            border: 1px solid rgba(94, 234, 212, 0.35);
            color: #A7F3D0;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            padding: 0.26rem 0.7rem;
            border-radius: 999px;
        }
        .pulse-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #34D399;
            box-shadow: 0 0 8px #34D399;
            display: inline-block;
        }
        .hero-title {
            font-size: 1.85rem;
            font-weight: 800;
            letter-spacing: -0.025em;
            margin: 0.35rem 0 0 0;
            line-height: 1.18;
            color: #FFFFFF;
            position: relative;
            z-index: 1;
        }
        .hero-sub {
            font-size: 0.92rem;
            color: #CBD5E1;
            margin: 0.35rem 0 1rem 0;
            position: relative;
            z-index: 1;
        }
        .banner-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 0.55rem;
            position: relative;
            z-index: 1;
        }
        .banner-pill {
            background: rgba(255, 255, 255, 0.09);
            border: 1px solid rgba(255, 255, 255, 0.18);
            backdrop-filter: blur(8px);
            border-radius: 10px;
            padding: 0.36rem 0.8rem;
            font-size: 0.77rem;
            color: #E2E8F0;
            font-weight: 500;
        }
        .banner-pill strong {
            color: #FFFFFF;
            font-family: 'JetBrains Mono', monospace;
            font-weight: 600;
        }

        /* Bento KPI Cards with Progress Track */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.9rem;
            margin-bottom: 1.15rem;
        }
        @media (max-width: 1150px) {
            .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        .kpi-card {
            background: rgba(255, 255, 255, 0.94);
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 1.05rem 1.12rem;
            box-shadow: 0 8px 20px -12px rgba(15, 23, 42, 0.12);
            position: relative;
            overflow: hidden;
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 14px 26px -12px rgba(15, 23, 42, 0.16);
        }
        .kpi-card::before {
            content: "";
            position: absolute;
            left: 0;
            top: 0;
            right: 0;
            height: 4px;
            background: linear-gradient(90deg, #0D9488, #2DD4BF);
        }
        .kpi-card.sky::before { background: linear-gradient(90deg, #0284C7, #38BDF8); }
        .kpi-card.emerald::before { background: linear-gradient(90deg, #059669, #34D399); }
        .kpi-card.amber::before { background: linear-gradient(90deg, #D97706, #FBBF24); }
        .kpi-card.alert {
            background: linear-gradient(180deg, #FFF1F2 0%, #FFFFFF 45%);
            border-color: #FECDD3;
        }
        .kpi-card.alert::before { background: linear-gradient(90deg, #E11D48, #FB7185); }

        .kpi-head {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 0.45rem;
        }
        .kpi-label {
            font-size: 0.72rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #64748B;
        }
        .kpi-icon {
            width: 28px;
            height: 28px;
            border-radius: 9px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.9rem;
            background: #F1F5F9;
        }
        .kpi-value {
            font-size: 1.72rem;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.12;
            font-variant-numeric: tabular-nums;
            letter-spacing: -0.02em;
        }
        .kpi-card.alert .kpi-value { color: #BE123C; }
        .kpi-bar-track {
            width: 100%;
            height: 5px;
            background: #E2E8F0;
            border-radius: 999px;
            margin: 0.55rem 0 0.45rem 0;
            overflow: hidden;
        }
        .kpi-bar-fill {
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #0D9488, #14B8A6);
        }
        .kpi-bar-fill.sky { background: linear-gradient(90deg, #0284C7, #38BDF8); }
        .kpi-bar-fill.emerald { background: linear-gradient(90deg, #059669, #34D399); }
        .kpi-bar-fill.amber { background: linear-gradient(90deg, #D97706, #F59E0B); }
        .kpi-bar-fill.alert { background: linear-gradient(90deg, #E11D48, #FB7185); }

        .kpi-foot {
            font-size: 0.76rem;
            color: #64748B;
            line-height: 1.35;
        }
        .badge-ok {
            display: inline-block;
            background: #DCFCE7;
            color: #166534;
            padding: 0.12rem 0.48rem;
            border-radius: 999px;
            font-size: 0.69rem;
            font-weight: 700;
        }
        .badge-red {
            display: inline-block;
            background: #FFE4E6;
            color: #BE123C;
            padding: 0.12rem 0.48rem;
            border-radius: 999px;
            font-size: 0.69rem;
            font-weight: 700;
        }

        /* Segmented Pill Tabs */
        div[data-testid="stTabs"] [role="tablist"] {
            gap: 0.45rem;
            background: #E9EFF6;
            padding: 0.36rem;
            border-radius: 14px;
            border: 1px solid #DCE5F0;
            width: fit-content;
            margin-bottom: 0.85rem;
        }
        div[data-testid="stTabs"] button[role="tab"] {
            border-radius: 10px !important;
            padding: 0.48rem 1.05rem !important;
            font-weight: 700 !important;
            font-size: 0.88rem !important;
            color: #475569 !important;
            border: none !important;
            background: transparent !important;
        }
        div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
            background: linear-gradient(135deg, #0F172A 0%, #0F766E 100%) !important;
            color: #FFFFFF !important;
            box-shadow: 0 4px 12px -4px rgba(15, 118, 110, 0.5) !important;
        }
        div[data-testid="stTabs"] div[data-baseweb="tab-highlight"] {
            display: none !important;
        }

        /* Chart & Dataframe Elevated Cards */
        div[data-testid="stPlotlyChart"],
        div[data-testid="stDataFrame"] {
            background: rgba(255, 255, 255, 0.96);
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 0.55rem 0.65rem 0.35rem 0.65rem;
            box-shadow: 0 6px 18px -10px rgba(15, 23, 42, 0.1);
        }

        /* Insight Strip */
        .insight-strip {
            background: linear-gradient(90deg, #FFFFFF 0%, #F0FDFA 100%);
            border: 1px solid #CCFBF1;
            border-left: 4px solid #0D9488;
            border-radius: 14px;
            padding: 0.85rem 1.15rem;
            margin-bottom: 1rem;
            font-size: 0.87rem;
            color: #1E293B;
            box-shadow: 0 4px 14px -10px rgba(13, 148, 136, 0.25);
        }

        /* Section Header */
        .section-header-box {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin: 1rem 0 0.55rem 0;
            padding-bottom: 0.35rem;
            border-bottom: 1px solid #E2E8F0;
        }
        .section-title {
            font-size: 1.06rem;
            font-weight: 800;
            color: #0F172A;
            letter-spacing: -0.01em;
        }
        .section-caption {
            font-size: 0.81rem;
            color: #64748B;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_fig(fig: go.Figure, height: int = 360, show_legend: bool = True) -> go.Figure:
    """Apply clean typography, transparent plot canvas, and balanced padding."""
    fig.update_layout(
        height=height,
        margin=dict(l=14, r=18, t=52, b=22),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Plus Jakarta Sans, sans-serif", color=PALETTE["ink"], size=12),
        title=dict(font=dict(size=15, color=PALETTE["ink"]), x=0.01, xanchor="left"),
        showlegend=show_legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
        hoverlabel=dict(bgcolor="#0F172A", font_color="#FFFFFF", font_size=12),
    )
    fig.update_xaxes(showgrid=False, linecolor=PALETTE["border"], tickfont=dict(color=PALETTE["muted"]))
    fig.update_yaxes(gridcolor="#EEF2F6", zerolinecolor=PALETTE["border"], tickfont=dict(color=PALETTE["muted"]))
    return fig


def section_header(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="section-header-box">'
        f'<span class="section-title">{title}</span>'
        f'<span class="section-caption">{subtitle}</span>'
        f"</div>",
        unsafe_allow_html=True,
    )


# ---------- Data loading ----------
@st.cache_data(show_spinner="Loading hospital warehouse...")
def load_tables(db_path: str, mtime: float) -> dict[str, pd.DataFrame]:
    """Load every table in the SQLite DB. mtime busts the cache when the file changes."""
    with closing(sqlite3.connect(db_path)) as conn:
        names = pd.read_sql(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'", conn
        )["name"].tolist()
        return {n: pd.read_sql(f'SELECT * FROM "{n}"', conn) for n in names}


@st.cache_data
def load_pipeline_summary(summary_path: str, mtime: float | None) -> dict:
    """Read pipeline_summary.json if present."""
    p = Path(summary_path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def pick_fact_table(tables: dict[str, pd.DataFrame]) -> str:
    for key in ("appointment", "fact"):
        for name in tables:
            if key in name.lower():
                return name
    return max(tables, key=lambda n: len(tables[n]))


def auto_join_dimensions(fact: pd.DataFrame, tables: dict[str, pd.DataFrame], fact_name: str) -> pd.DataFrame:
    """Join dimension attributes (department name/capacity, doctor name, patient age/gender)."""
    df = fact.copy()
    for col in list(fact.columns):
        low = col.lower()
        if not (low.endswith("_id") or low.endswith("_key")):
            continue
        stem = low.rsplit("_", 1)[0]
        for tname, tdf in tables.items():
            if tname == fact_name or stem not in tname.lower() or col not in tdf.columns:
                continue
            extra_cols = [
                c
                for c in tdf.columns
                if c != col
                and c not in df.columns
                and (
                    "name" in c.lower()
                    or any(k in c.lower() for k in ("age", "gender", "bed_capacity", "capacity"))
                )
            ]
            if extra_cols:
                try:
                    df = df.merge(tdf[[col] + extra_cols].drop_duplicates(col), on=col, how="left")
                except Exception:
                    pass
            break
    return df


def parse_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Convert text date/time columns (including pandas 3.x StringDtype) to datetime."""
    for c in df.columns:
        is_text = pd.api.types.is_string_dtype(df[c]) or df[c].dtype == "object"
        if is_text and any(k in c.lower() for k in ("date", "time")):
            parsed = pd.to_datetime(df[c], errors="coerce")
            if parsed.notna().mean() > 0.8:
                df[c] = parsed
    return df


def find_col(df: pd.DataFrame, keywords: tuple[str, ...], kinds: bool | None = None) -> str | None:
    for c in df.columns:
        if any(k in c.lower() for k in keywords):
            if kinds is None or pd.api.types.is_datetime64_any_dtype(df[c]) == kinds:
                return c
    return None


def assign_age_group(series: pd.Series) -> pd.Series:
    """Bucket numeric patient ages into standard operational age bands."""
    ages = pd.to_numeric(series, errors="coerce")
    bins = [-1, 17, 35, 55, 130]
    labels = ["0-17", "18-35", "36-55", "56+"]
    grouped = pd.cut(ages, bins=bins, labels=labels).astype("object").fillna("Unknown")
    return grouped.astype(str)


def compute_department_capacity(
    df: pd.DataFrame,
    tables: dict[str, pd.DataFrame],
    date_col: str | None,
    dept_col: str | None,
) -> pd.DataFrame:
    """Compute average daily appointments per department vs dim_department.bed_capacity."""
    if not (date_col and dept_col and len(df)):
        return pd.DataFrame()

    n_days = max(1, df[date_col].dt.date.nunique())
    daily = df.groupby([df[date_col].dt.date, dept_col]).size().reset_index(name="daily_appts")
    dept_stats = (
        daily.groupby(dept_col)["daily_appts"]
        .agg(active_days="count", total_appointments="sum", peak_daily_appts="max")
        .reset_index()
    )
    dept_stats["avg_daily_appts"] = (dept_stats["total_appointments"] / n_days).round(2)

    cap_col = find_col(df, ("bed_capacity", "capacity"))
    if cap_col:
        caps = df[[dept_col, cap_col]].drop_duplicates(dept_col)
        dept_stats = dept_stats.merge(caps, on=dept_col, how="left")
    elif "dim_department" in tables and dept_col in tables["dim_department"].columns:
        dim_dept = tables["dim_department"]
        cap_in_dim = find_col(dim_dept, ("bed_capacity", "capacity"))
        if cap_in_dim:
            dept_stats = dept_stats.merge(
                dim_dept[[dept_col, cap_in_dim]].drop_duplicates(dept_col), on=dept_col, how="left"
            )
            cap_col = cap_in_dim

    if cap_col and cap_col in dept_stats.columns:
        dept_stats["bed_capacity"] = pd.to_numeric(dept_stats[cap_col], errors="coerce").fillna(0)
    else:
        dept_stats["bed_capacity"] = 0

    dept_stats["load_pct"] = (
        (dept_stats["avg_daily_appts"] / dept_stats["bed_capacity"].replace(0, pd.NA)) * 100
    ).astype(float).round(1).fillna(0.0)
    dept_stats["peak_load_pct"] = (
        (dept_stats["peak_daily_appts"] / dept_stats["bed_capacity"].replace(0, pd.NA)) * 100
    ).astype(float).round(1).fillna(0.0)
    dept_stats["peak_vs_avg"] = (
        dept_stats["peak_daily_appts"] / dept_stats["avg_daily_appts"].replace(0, pd.NA)
    ).round(2)
    dept_stats["over_90_flag"] = dept_stats["load_pct"] > 90.0
    dept_stats["status_flag"] = dept_stats["over_90_flag"].map(
        {True: "CRITICAL (>90%)", False: "NORMAL (<=90%)"}
    )
    return dept_stats.sort_values("load_pct", ascending=False).reset_index(drop=True)


# ---------- Missing DB state ----------
if not DB_PATH.exists():
    st.title("🏥 Hospital Capacity Dashboard")
    st.error("Database not found.")
    st.markdown(
        f"Expected file:\n\n`{DB_PATH}`\n\n"
        "Copy your `scripts/` and `data/` folders into this project, or run:\n\n"
        "```\npython scripts/01_generate_data.py\npython scripts/02_etl_pipeline.py\n```\n"
        "Then refresh this page. You can also set the `HOSPITAL_DB` environment variable to a custom path."
    )
    st.stop()

inject_custom_css()

# ---------- Load ----------
tables = load_tables(str(DB_PATH), DB_PATH.stat().st_mtime)
if not tables:
    st.error("The database has no tables.")
    st.stop()

summary_mtime = SUMMARY_PATH.stat().st_mtime if SUMMARY_PATH.exists() else None
pipeline_summary = load_pipeline_summary(str(SUMMARY_PATH), summary_mtime)

fact_name = pick_fact_table(tables)
raw_df = parse_dates(auto_join_dimensions(tables[fact_name], tables, fact_name))

date_col = find_col(raw_df, ("date", "time"), kinds=True)
dept_col = (
    find_col(raw_df, ("department_name", "dept_name", "specialty_name"))
    or find_col(raw_df, ("department", "dept", "specialty"))
)
doctor_col = (
    find_col(raw_df, ("doctor_name", "physician_name"))
    or find_col(raw_df, ("doctor_id", "doctor"))
)
status_col = find_col(raw_df, ("status", "outcome"))
patient_col = find_col(raw_df, ("patient_id", "patient"))
wait_col = find_col(raw_df, ("wait",))
age_col = find_col(raw_df, ("age",))
gender_col = find_col(raw_df, ("gender", "sex"))

if age_col:
    raw_df["age_group"] = assign_age_group(raw_df[age_col])

df = raw_df.copy()

# ---------- Sidebar filters ----------
st.sidebar.markdown(
    """
    <div class="sidebar-brand">
        <div class="sidebar-brand-title">🩺 PulseGrid Analytics</div>
        <div class="sidebar-brand-sub">WAREHOUSE · READ-ONLY MODE</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.sidebar.markdown('<div class="sidebar-section-label">Time &amp; Clinic Scope</div>', unsafe_allow_html=True)

if date_col and raw_df[date_col].notna().any():
    dmin, dmax = raw_df[date_col].min().date(), raw_df[date_col].max().date()
    picked = st.sidebar.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
    if isinstance(picked, tuple) and len(picked) == 2:
        df = df[(df[date_col].dt.date >= picked[0]) & (df[date_col].dt.date <= picked[1])]
else:
    dmin = dmax = None

if dept_col:
    dept_opts = sorted(raw_df[dept_col].dropna().astype(str).unique())
    sel_depts = st.sidebar.multiselect("Department", dept_opts, default=dept_opts)
    df = df[df[dept_col].astype(str).isin(sel_depts)]

if status_col:
    status_opts = sorted(raw_df[status_col].dropna().astype(str).unique())
    sel_status = st.sidebar.multiselect("Appointment status", status_opts, default=status_opts)
    df = df[df[status_col].astype(str).isin(sel_status)]

st.sidebar.markdown('<div class="sidebar-section-label">Patient Demographics</div>', unsafe_allow_html=True)
if age_col:
    present_groups = [g for g in AGE_GROUP_ORDER if g in set(raw_df["age_group"].unique())]
    sel_ages = st.sidebar.multiselect("Age group", present_groups, default=present_groups)
    df = df[df["age_group"].isin(sel_ages)]

if gender_col:
    gender_opts = sorted(raw_df[gender_col].dropna().astype(str).unique())
    sel_genders = st.sidebar.multiselect("Gender", gender_opts, default=gender_opts)
    df = df[df[gender_col].astype(str).isin(sel_genders)]

st.sidebar.divider()
st.sidebar.caption("Synthetic operational dataset · Patient IDs isolated · No clinical advice")

# Precompute status flags & department capacity
if status_col and len(df):
    status_low = df[status_col].astype(str).str.lower()
    df["_is_completed"] = status_low.str.contains("complet|attend")
    df["_is_noshow"] = status_low.str.contains("no.?show")
    df["_is_noshow_or_cancel"] = status_low.str.contains("no.?show|cancel|miss")
else:
    df["_is_completed"] = False
    df["_is_noshow"] = False
    df["_is_noshow_or_cancel"] = False

cap_df = compute_department_capacity(df, tables, date_col, dept_col)

# ---------- Top Hero Banner ----------
data_range_label = (
    f"{df[date_col].min().strftime('%d %b %Y')} → {df[date_col].max().strftime('%d %b %Y')}"
    if date_col and len(df)
    else (f"{dmin.strftime('%d %b %Y')} → {dmax.strftime('%d %b %Y')}" if dmin and dmax else "Unavailable")
)
last_run_utc = pipeline_summary.get("pipeline_run_utc", "Not recorded")
run_secs = pipeline_summary.get("run_time_seconds")
last_run_label = f"{last_run_utc} ({run_secs}s)" if run_secs is not None else str(last_run_utc)

st.markdown(
    f"""
    <div class="hero-banner">
        <div class="hero-grid-overlay"></div>
        <svg class="hero-ecg" viewBox="0 0 220 60" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M0 32 H45 L56 18 L66 48 L78 8 L90 52 L100 32 H140 L150 22 L160 40 L170 32 H220"
                  stroke="#5EEAD4" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div class="hero-top-row">
            <div class="hero-eyebrow">PulseGrid · Hospital Operations Observatory</div>
            <div class="status-chip"><span class="pulse-dot"></span> WAREHOUSE LIVE</div>
        </div>
        <h1 class="hero-title">🏥 Hospital Capacity &amp; Bottleneck Dashboard</h1>
        <div class="hero-sub">Real-time operational lens across outpatient demand, bed-capacity pressure, wait times, and clinician load.</div>
        <div class="banner-pills">
            <span class="banner-pill">📅 Data Range: <strong>{data_range_label}</strong></span>
            <span class="banner-pill">⚙️ Last Pipeline Run: <strong>{last_run_label}</strong></span>
            <span class="banner-pill">🗄️ Source: <strong>{DB_PATH.name}</strong></span>
            <span class="banner-pill">📊 Filtered Scope: <strong>{len(df):,}</strong> / {len(raw_df):,}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- Bento KPI Cards ----------
total_appts = len(df)
scope_pct = (total_appts / max(1, len(raw_df))) * 100.0
unique_patients = int(df[patient_col].nunique()) if patient_col and len(df) else 0
patient_ratio = min(100.0, (unique_patients / max(1, len(tables.get("dim_patient", df)))) * 100.0)
completed_rate = float(df["_is_completed"].mean()) if len(df) else 0.0
noshow_rate = float(df["_is_noshow"].mean()) if len(df) else 0.0
noshow_cancel_rate = float(df["_is_noshow_or_cancel"].mean()) if len(df) else 0.0

if not cap_df.empty and cap_df["bed_capacity"].sum() > 0:
    total_avg_daily = float(cap_df["avg_daily_appts"].sum())
    total_beds = float(cap_df["bed_capacity"].sum())
    overall_cap_pct = (total_avg_daily / total_beds) * 100.0
    flagged_depts = int(cap_df["over_90_flag"].sum())
    peak_dept_row = cap_df.iloc[0]
    cap_kpi_val = f"{overall_cap_pct:.1f}%"
    cap_bar_w = min(100.0, overall_cap_pct)
    cap_kpi_foot = (
        f"<span class='badge-red'>{flagged_depts} dept(s) &gt; 90%</span> · Peak: {peak_dept_row[dept_col]} ({peak_dept_row['load_pct']:.1f}%)"
        if flagged_depts > 0
        else f"<span class='badge-ok'>0 depts &gt; 90%</span> · Peak: {peak_dept_row[dept_col]} ({peak_dept_row['load_pct']:.1f}%)"
    )
    cap_card_cls = "kpi-card alert" if flagged_depts > 0 else "kpi-card"
    cap_bar_cls = "kpi-bar-fill alert" if flagged_depts > 0 else "kpi-bar-fill"
else:
    cap_kpi_val = "N/A"
    cap_bar_w = 0.0
    cap_kpi_foot = "No capacity data for current filter"
    cap_card_cls = "kpi-card"
    cap_bar_cls = "kpi-bar-fill"

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-head"><span class="kpi-label">Appointments</span><span class="kpi-icon">📅</span></div>
            <div class="kpi-value">{total_appts:,}</div>
            <div class="kpi-bar-track"><div class="kpi-bar-fill" style="width:{scope_pct:.1f}%"></div></div>
            <div class="kpi-foot">{scope_pct:.1f}% of total warehouse volume</div>
        </div>
        <div class="kpi-card sky">
            <div class="kpi-head"><span class="kpi-label">Unique Patients</span><span class="kpi-icon">🧑‍🤝‍🧑</span></div>
            <div class="kpi-value">{unique_patients:,}</div>
            <div class="kpi-bar-track"><div class="kpi-bar-fill sky" style="width:{patient_ratio:.1f}%"></div></div>
            <div class="kpi-foot">{patient_ratio:.1f}% of registered patient cohort</div>
        </div>
        <div class="kpi-card emerald">
            <div class="kpi-head"><span class="kpi-label">Completed Rate</span><span class="kpi-icon">✅</span></div>
            <div class="kpi-value">{completed_rate:.1%}</div>
            <div class="kpi-bar-track"><div class="kpi-bar-fill emerald" style="width:{completed_rate*100:.1f}%"></div></div>
            <div class="kpi-foot">Attended outpatient consultations</div>
        </div>
        <div class="kpi-card amber">
            <div class="kpi-head"><span class="kpi-label">No-Show / Cancel</span><span class="kpi-icon">⏳</span></div>
            <div class="kpi-value">{noshow_cancel_rate:.1%}</div>
            <div class="kpi-bar-track"><div class="kpi-bar-fill amber" style="width:{noshow_cancel_rate*100:.1f}%"></div></div>
            <div class="kpi-foot">Pure no-show rate: {noshow_rate:.1%}</div>
        </div>
        <div class="{cap_card_cls}">
            <div class="kpi-head"><span class="kpi-label">Bed Capacity Load</span><span class="kpi-icon">🛏️</span></div>
            <div class="kpi-value">{cap_kpi_val}</div>
            <div class="kpi-bar-track"><div class="{cap_bar_cls}" style="width:{cap_bar_w:.1f}%"></div></div>
            <div class="kpi-foot">{cap_kpi_foot}</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if len(df) == 0:
    st.warning("No appointments match the current sidebar filters. Adjust your filter selection to view charts and tables.")

tab1, tab2, tab3, tab4 = st.tabs(["Overview", "Capacity & Load", "Explore tables", "Pipeline"])

# ---------- TAB 1: Overview ----------
with tab1:
    if len(df):
        insights = []
        if dept_col:
            vc = df[dept_col].value_counts()
            insights.append(f"<strong>Busiest unit:</strong> {vc.index[0]} ({int(vc.iloc[0]):,} visits)")
        if not cap_df.empty:
            top_cap = cap_df.iloc[0]
            insights.append(
                f"<strong>Highest bed pressure:</strong> {top_cap[dept_col]} at {top_cap['load_pct']:.1f}% avg "
                f"({top_cap['peak_load_pct']:.1f}% peak vs {int(top_cap['bed_capacity'])} beds)"
            )
        if wait_col and df[wait_col].notna().any():
            insights.append(f"<strong>Mean wait:</strong> {df[wait_col].mean():.1f} min")
        if insights:
            st.markdown(
                f'<div class="insight-strip">💡 {" &nbsp;·&nbsp; ".join(insights)}</div>',
                unsafe_allow_html=True,
            )

        c1, c2 = st.columns(2)
        if date_col:
            monthly = df.set_index(date_col).resample("MS").size().reset_index(name="appointments")
            fig_month = px.area(
                monthly,
                x=date_col,
                y="appointments",
                markers=True,
                title="Monthly Appointment Demand Pulse",
                color_discrete_sequence=[PALETTE["teal"]],
            )
            fig_month.update_traces(
                line=dict(width=2.8, shape="spline"),
                marker=dict(size=6, color="#0F172A", line=dict(width=1.5, color="#FFFFFF")),
                fillcolor="rgba(13, 148, 136, 0.14)",
            )
            if len(monthly):
                peak_m = monthly.loc[monthly["appointments"].idxmax()]
                fig_month.add_annotation(
                    x=peak_m[date_col],
                    y=peak_m["appointments"],
                    text=f"Peak: {int(peak_m['appointments']):,}",
                    showarrow=True,
                    arrowhead=2,
                    ax=0,
                    ay=-28,
                    bgcolor="#0F172A",
                    font=dict(color="#FFFFFF", size=11),
                    borderpad=4,
                )
            c1.plotly_chart(
                style_fig(fig_month, show_legend=False).update_layout(margin=dict(l=14, r=30, t=52, b=24)),
                width="stretch",
            )

        if dept_col:
            by_dept = df[dept_col].value_counts().reset_index()
            by_dept.columns = [dept_col, "appointments"]
            by_dept["share"] = (by_dept["appointments"] / max(1, len(df)) * 100).round(1)
            by_dept = by_dept.sort_values("appointments")
            max_dept_val = int(by_dept["appointments"].max()) if len(by_dept) else 1
            fig_dept = px.bar(
                by_dept,
                x="appointments",
                y=dept_col,
                orientation="h",
                text=by_dept.apply(lambda r: f"{int(r['appointments']):,} ({r['share']:.1f}%)", axis=1),
                title="Department Volume & Share",
                color="appointments",
                color_continuous_scale=["#99F6E4", "#0D9488", "#0F172A"],
            )
            fig_dept.update_traces(textposition="outside", cliponaxis=False)
            fig_dept.update_coloraxes(showscale=False)
            fig_dept.update_xaxes(range=[0, max_dept_val * 1.46], title="Appointments")
            fig_dept.update_yaxes(title="")
            c2.plotly_chart(style_fig(fig_dept, show_legend=False), width="stretch")

        c3, c4 = st.columns([1.0, 1.38])
        if status_col:
            status_counts = df[status_col].value_counts().reset_index()
            status_counts.columns = [status_col, "count"]
            status_colors = {
                "Completed": PALETTE["teal"],
                "No-Show": PALETTE["coral"],
                "Cancelled": PALETTE["amber"],
                "Scheduled": PALETTE["sky"],
            }
            fig_status = px.pie(
                status_counts,
                names=status_col,
                values="count",
                hole=0.62,
                title="Appointment Outcome Mix",
                color=status_col,
                color_discrete_map=status_colors,
            )
            fig_status.update_traces(
                textposition="inside",
                textinfo="percent",
                marker=dict(line=dict(color="#FFFFFF", width=2.5)),
            )
            style_fig(fig_status, height=390)
            fig_status.update_layout(
                legend=dict(orientation="h", yanchor="top", y=-0.06, xanchor="center", x=0.5),
                margin=dict(l=14, r=14, t=52, b=48),
                annotations=[
                    dict(
                        text=f"<b>{len(df):,}</b><br><span style='font-size:11px;color:#64748B'>Visits</span>",
                        x=0.5,
                        y=0.5,
                        font_size=18,
                        showarrow=False,
                    )
                ],
            )
            c3.plotly_chart(fig_status, width="stretch")

        if not cap_df.empty:
            fig_cap = go.Figure()
            bar_colors = [PALETTE["coral"] if flag else PALETTE["teal"] for flag in cap_df["over_90_flag"]]
            fig_cap.add_trace(
                go.Bar(
                    x=cap_df[dept_col],
                    y=cap_df["load_pct"],
                    marker_color=bar_colors,
                    text=[f"{v:.1f}%" for v in cap_df["load_pct"]],
                    textposition="outside",
                    name="Avg Daily Load %",
                    customdata=cap_df[["avg_daily_appts", "bed_capacity", "peak_daily_appts"]],
                    hovertemplate=(
                        "<b>%{x}</b><br>"
                        "Avg Daily Load: %{y:.1f}%<br>"
                        "Avg Daily Appts: %{customdata[0]:.1f}<br>"
                        "Bed Capacity: %{customdata[1]:.0f}<extra></extra>"
                    ),
                )
            )
            fig_cap.add_trace(
                go.Scatter(
                    x=cap_df[dept_col],
                    y=cap_df["peak_load_pct"],
                    mode="markers",
                    name="Peak Day Load %",
                    marker=dict(symbol="diamond", size=10, color="#0F172A", line=dict(width=1.5, color="#FFFFFF")),
                    hovertemplate="<b>%{x}</b><br>Peak Day Load: %{y:.1f}%<extra></extra>",
                )
            )
            fig_cap.add_hline(
                y=90,
                line_dash="dash",
                line_color=PALETTE["coral"],
                line_width=2,
                annotation_text="90% Alert Threshold",
                annotation_position="top right",
                annotation_font_color=PALETTE["coral"],
            )
            max_cap_y = max(112.0, float(cap_df["peak_load_pct"].max()) * 1.15)
            fig_cap.update_layout(
                title="Bed Capacity Pressure (Avg & Peak)",
                yaxis_title="Load % of Bed Capacity",
                yaxis_range=[0, max_cap_y],
            )
            style_fig(fig_cap, height=390)
            fig_cap.update_layout(
                legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1.0),
                margin=dict(l=14, r=18, t=72, b=28),
            )
            c4.plotly_chart(fig_cap, width="stretch")

        if status_col:
            section_header(
                "No-Show Rate Diagnostics",
                "Share of booked visits resulting in patient no-show by department and clinic hour",
            )
            n1, n2 = st.columns(2)
            overall_ns_pct = round(float(df["_is_noshow"].mean()) * 100, 2)

            if dept_col:
                ns_dept = (
                    df.groupby(dept_col)["_is_noshow"]
                    .agg(no_show_rate=lambda s: round(s.mean() * 100, 2), appointments="count")
                    .reset_index()
                    .sort_values("no_show_rate", ascending=False)
                )
                max_ns = float(ns_dept["no_show_rate"].max()) if len(ns_dept) else 10.0
                fig_ns_dept = px.bar(
                    ns_dept,
                    x=dept_col,
                    y="no_show_rate",
                    text="no_show_rate",
                    title="No-Show Rate by Department (%)",
                    color="no_show_rate",
                    color_continuous_scale=["#FDE68A", "#F97316", "#E11D48"],
                    hover_data=["appointments"],
                )
                fig_ns_dept.update_traces(
                    texttemplate="%{text:.1f}%",
                    textposition="inside",
                    insidetextanchor="middle",
                    textfont=dict(color="#0F172A", size=12),
                )
                fig_ns_dept.add_hline(
                    y=overall_ns_pct,
                    line_dash="dot",
                    line_color="#0F172A",
                    annotation_text=f"Overall Avg {overall_ns_pct:.1f}%",
                    annotation_position="top right",
                    annotation_yshift=10,
                )
                fig_ns_dept.update_coloraxes(showscale=False)
                fig_ns_dept.update_yaxes(title="No-Show Rate (%)", range=[0, max(max_ns, overall_ns_pct) * 1.25])
                fig_ns_dept.update_xaxes(title="")
                n1.plotly_chart(style_fig(fig_ns_dept, show_legend=False), width="stretch")

            if date_col:
                tmp_hr = df.assign(hour=df[date_col].dt.hour)
                ns_hr = (
                    tmp_hr.groupby("hour")["_is_noshow"]
                    .agg(no_show_rate=lambda s: round(s.mean() * 100, 2), appointments="count")
                    .reset_index()
                    .sort_values("hour")
                )
                fig_ns_hr = px.area(
                    ns_hr,
                    x="hour",
                    y="no_show_rate",
                    markers=True,
                    title="No-Show Rate by Hour of Day (%)",
                    color_discrete_sequence=[PALETTE["coral"]],
                    hover_data=["appointments"],
                )
                fig_ns_hr.update_traces(
                    line=dict(width=2.6, shape="spline"),
                    marker=dict(size=7, color="#9F1239", line=dict(width=1.5, color="#FFFFFF")),
                    fillcolor="rgba(225, 29, 72, 0.10)",
                )
                fig_ns_hr.add_vrect(
                    x0=8,
                    x1=12,
                    fillcolor="rgba(13, 148, 136, 0.07)",
                    line_width=0,
                    annotation_text="Morning Rush",
                    annotation_position="top left",
                    annotation_font_color=PALETTE["teal_dark"],
                )
                hr_min = float(ns_hr["hour"].min()) - 0.6 if len(ns_hr) else 7.4
                hr_max = float(ns_hr["hour"].max()) + 0.6 if len(ns_hr) else 20.6
                fig_ns_hr.update_xaxes(dtick=1, range=[hr_min, hr_max], title="Hour of Day (24h)")
                fig_ns_hr.update_yaxes(title="No-Show Rate (%)")
                n2.plotly_chart(style_fig(fig_ns_hr, show_legend=False), width="stretch")

# ---------- TAB 2: Capacity & Load ----------
with tab2:
    if date_col and len(df):
        tmp = df.copy()
        tmp["weekday"] = tmp[date_col].dt.day_name()
        tmp["hour"] = tmp[date_col].dt.hour

        if tmp["hour"].nunique() > 1:
            heat_piv = (
                tmp.groupby(["weekday", "hour"])
                .size()
                .unstack(fill_value=0)
                .reindex(WEEKDAY_ORDER)
                .fillna(0)
            )
            fig_heat = px.imshow(
                heat_piv,
                labels=dict(x="Hour of Day", y="Weekday", color="Appointments"),
                x=[f"{h:02d}:00" for h in heat_piv.columns],
                y=heat_piv.index.tolist(),
                color_continuous_scale=["#F0FDFA", "#5EEAD4", "#0D9488", "#0F172A"],
                aspect="auto",
                title="Clinic Load Mosaic Heatmap (Weekday × Hour)",
            )
            fig_heat.update_traces(xgap=3, ygap=3)
            st.plotly_chart(style_fig(fig_heat, height=380, show_legend=False), width="stretch")
        else:
            wd = tmp["weekday"].value_counts().reindex(WEEKDAY_ORDER).reset_index()
            wd.columns = ["weekday", "n"]
            fig_wd = px.bar(
                wd, x="weekday", y="n", title="Load by Weekday", color_discrete_sequence=[PALETTE["teal"]]
            )
            st.plotly_chart(style_fig(fig_wd, show_legend=False), width="stretch")

        section_header(
            "Wait Time Analysis",
            "Mean consultation wait duration (minutes) across departments and clinic weekdays",
        )
        if wait_col and tmp[wait_col].notna().any():
            mean_wait_all = float(tmp[wait_col].mean())
            w1, w2 = st.columns(2)
            if dept_col:
                wait_dept = (
                    tmp.dropna(subset=[wait_col])
                    .groupby(dept_col)[wait_col]
                    .agg(avg_wait="mean", completed_visits="count")
                    .reset_index()
                    .sort_values("avg_wait", ascending=False)
                )
                wait_dept["avg_wait"] = wait_dept["avg_wait"].round(1)
                max_w_dept = float(wait_dept["avg_wait"].max()) if len(wait_dept) else 30.0
                fig_wd_dept = px.bar(
                    wait_dept,
                    x=dept_col,
                    y="avg_wait",
                    text="avg_wait",
                    title="Average Wait Time by Department (min)",
                    color="avg_wait",
                    color_continuous_scale=["#BAE6FD", "#0284C7", "#1E3A8A"],
                    hover_data=["completed_visits"],
                )
                fig_wd_dept.add_hline(
                    y=mean_wait_all,
                    line_dash="dot",
                    line_color="#0F172A",
                    annotation_text=f"Mean {mean_wait_all:.1f}m",
                    annotation_position="top right",
                    annotation_yshift=10,
                )
                fig_wd_dept.update_traces(
                    texttemplate="%{text:.1f}m",
                    textposition="inside",
                    insidetextanchor="middle",
                )
                fig_wd_dept.update_coloraxes(showscale=False)
                fig_wd_dept.update_yaxes(title="Avg Wait (min)", range=[0, max(max_w_dept, mean_wait_all) * 1.24])
                fig_wd_dept.update_xaxes(title="")
                w1.plotly_chart(style_fig(fig_wd_dept, show_legend=False), width="stretch")

            wait_day = (
                tmp.dropna(subset=[wait_col])
                .groupby("weekday")[wait_col]
                .agg(avg_wait="mean", completed_visits="count")
                .reindex(WEEKDAY_ORDER)
                .reset_index()
            )
            wait_day["avg_wait"] = wait_day["avg_wait"].round(1)
            max_w_day = float(wait_day["avg_wait"].max()) if wait_day["avg_wait"].notna().any() else 30.0
            fig_wait_day = px.bar(
                wait_day,
                x="weekday",
                y="avg_wait",
                text="avg_wait",
                title="Average Wait Time by Weekday (min)",
                color="avg_wait",
                color_continuous_scale=["#99F6E4", "#0D9488", "#0F172A"],
                hover_data=["completed_visits"],
            )
            fig_wait_day.add_hline(
                y=mean_wait_all,
                line_dash="dot",
                line_color="#0F172A",
                annotation_text=f"Mean {mean_wait_all:.1f}m",
                annotation_position="top right",
                annotation_yshift=10,
            )
            fig_wait_day.update_traces(
                texttemplate="%{text:.1f}m",
                textposition="inside",
                insidetextanchor="middle",
            )
            fig_wait_day.update_coloraxes(showscale=False)
            fig_wait_day.update_yaxes(title="Avg Wait (min)", range=[0, max(max_w_day, mean_wait_all) * 1.24])
            fig_wait_day.update_xaxes(title="")
            w2.plotly_chart(style_fig(fig_wait_day, show_legend=False), width="stretch")
        else:
            st.info("No numeric wait time records found in the current selection.")

        if not cap_df.empty:
            section_header(
                "Daily Load vs Bed Capacity by Department",
                "Departments above 90% average daily load relative to bed capacity are highlighted in red",
            )
            cap_display = cap_df[
                [
                    dept_col,
                    "avg_daily_appts",
                    "bed_capacity",
                    "load_pct",
                    "peak_daily_appts",
                    "peak_load_pct",
                    "peak_vs_avg",
                    "status_flag",
                ]
            ].rename(
                columns={
                    dept_col: "Department",
                    "avg_daily_appts": "Avg Daily Appts",
                    "bed_capacity": "Bed Capacity",
                    "load_pct": "Avg Load %",
                    "peak_daily_appts": "Peak Daily Appts",
                    "peak_load_pct": "Peak Load %",
                    "peak_vs_avg": "Peak / Avg",
                    "status_flag": "Capacity Status",
                }
            )

            def _highlight_over_90(row: pd.Series) -> list[str]:
                if row["Avg Load %"] > 90.0:
                    return ["background-color: #FFE4E6; color: #9F1239; font-weight: 700;"] * len(row)
                return [""] * len(row)

            st.dataframe(
                cap_display.style.apply(_highlight_over_90, axis=1).format(
                    {
                        "Avg Daily Appts": "{:.2f}",
                        "Bed Capacity": "{:.0f}",
                        "Avg Load %": "{:.1f}%",
                        "Peak Daily Appts": "{:.0f}",
                        "Peak Load %": "{:.1f}%",
                        "Peak / Avg": "{:.2f}x",
                    }
                ),
                width="stretch",
                hide_index=True,
            )

        if doctor_col:
            section_header(
                "Doctor Workload & Service Pressure",
                "Total appointments handled, no-show rate, and average wait time per doctor",
            )
            group_cols = [doctor_col] + ([dept_col] if dept_col and dept_col != doctor_col else [])
            agg_spec: dict = {
                "appointments": ("_is_noshow", "count"),
                "no_show_rate_pct": ("_is_noshow", lambda s: round(s.mean() * 100, 1)),
            }
            if wait_col:
                agg_spec["avg_wait_min"] = (wait_col, lambda s: round(s.mean(), 1) if s.notna().any() else 0.0)
            doc_tbl = tmp.groupby(group_cols).agg(**agg_spec).reset_index()
            doc_tbl = doc_tbl.sort_values("appointments", ascending=False).reset_index(drop=True)
            rename_doc = {
                doctor_col: "Doctor",
                dept_col: "Department",
                "appointments": "Appointments",
                "avg_wait_min": "Avg Wait (min)",
                "no_show_rate_pct": "No-Show Rate (%)",
            }
            doc_display = doc_tbl.rename(columns=rename_doc)
            fmt_map = {"Appointments": "{:,}", "No-Show Rate (%)": "{:.1f}%"}
            if "Avg Wait (min)" in doc_display.columns:
                fmt_map["Avg Wait (min)"] = "{:.1f}"
            st.dataframe(
                doc_display.style.format(fmt_map),
                width="stretch",
                hide_index=True,
            )
    else:
        st.info("No date/time records available in the current selection for load analysis.")

# ---------- TAB 3: Explore tables ----------
with tab3:
    section_header(
        "Warehouse Table Explorer",
        "Inspect normalized dimension and fact tables and export filtered appointment data",
    )
    t = st.selectbox("Select Warehouse Table", list(tables), index=list(tables).index(fact_name))
    st.caption(f"{len(tables[t]):,} rows × {tables[t].shape[1]} columns (showing first 500 rows)")
    st.dataframe(tables[t].head(500), width="stretch")
    export_df = df.drop(columns=[c for c in df.columns if c.startswith("_")], errors="ignore")
    st.download_button(
        "Download filtered fact data (CSV)",
        export_df.to_csv(index=False),
        "filtered_hospital_appointments.csv",
        mime="text/csv",
    )

# ---------- TAB 4: Pipeline ----------
with tab4:
    section_header(
        "ETL Pipeline Audit & Lineage",
        "Last execution metrics, cleaning summary, and raw pipeline metadata",
    )
    if pipeline_summary:
        raw_run = str(pipeline_summary.get("pipeline_run_utc", "N/A"))
        run_short = raw_run.replace("T", " ").replace("Z", "")
        run_date = run_short.split(" ")[0] if " " in run_short else run_short
        run_time = f"{run_short.split(' ')[1]} UTC" if " " in run_short else "UTC"
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Last Run Date", run_date, delta=run_time, delta_color="off")
        p2.metric("Run Duration", f"{pipeline_summary.get('run_time_seconds', 'N/A')}s")
        p3.metric("Fact Rows Loaded", f"{pipeline_summary.get('table_row_counts', {}).get(fact_name, len(raw_df)):,}")
        p4.metric("Total Rows Cleaned/Removed", f"{pipeline_summary.get('total_rows_removed', 0):,}")

        details = pipeline_summary.get("details", {})
        if details:
            st.subheader("Table Cleaning Summary")
            summary_rows = [
                {
                    "Table": tbl,
                    "Raw Rows": info.get("raw_rows"),
                    "Clean Rows Loaded": info.get("clean_rows"),
                    "Rows Removed": info.get("rows_removed"),
                }
                for tbl, info in details.items()
            ]
            st.dataframe(pd.DataFrame(summary_rows), width="stretch", hide_index=True)

        with st.expander("Raw pipeline_summary.json", expanded=True):
            st.json(pipeline_summary)
    else:
        st.info(f"`{SUMMARY_PATH.name}` not found.")
