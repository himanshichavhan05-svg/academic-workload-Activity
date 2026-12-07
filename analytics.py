import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

DB_PATH = "tracker.db"


def load_and_clean_data(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    query = """
    SELECT
        h.id,
        h.email,
        COALESCE(NULLIF(TRIM(u.name), ''), h.email) AS faculty_name,
        h.date_key,
        h.type,
        h.department,
        h.work_type,
        h.course,
        h.subject_or_task,
        h.start_time,
        h.end_time,
        h.section,
        h.academic_year,
        h.semester
    FROM history h
    LEFT JOIN users u ON TRIM(LOWER(h.email)) = TRIM(LOWER(u.email))
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        return df

    df["date"] = pd.to_datetime(df["date_key"], errors="coerce")
    start_dt = pd.to_datetime(df["date_key"].astype(str) + " " + df["start_time"].astype(str), errors="coerce")
    end_dt = pd.to_datetime(df["date_key"].astype(str) + " " + df["end_time"].astype(str), errors="coerce")

    df["duration_hours"] = ((end_dt - start_dt).dt.total_seconds() / 3600.0).fillna(0.0)
    df = df[(df["duration_hours"] > 0) & (df["duration_hours"] <= 12)].copy()

    non_productive = {"Lunch", "Half Day", "Holiday"}
    df["type_clean"] = df["type"].fillna("Other").astype(str).str.strip()
    df = df[df["type_clean"] != "Holiday"].copy()

    df["course_clean"] = (
        df["course"]
        .fillna(df["department"])
        .fillna("General")
        .astype(str)
        .str.strip()
        .replace("", "General")
    )

    df["work_type_clean"] = df.apply(
        lambda r: str(r["work_type"]).strip().upper()
        if pd.notna(r["work_type"]) and str(r["work_type"]).strip()
        else ("NON_TEACHING" if r["type_clean"] in non_productive else "TEACHING"),
        axis=1,
    )

    return df


def run_analysis(df):
    if df.empty:
        print("No valid duration records found in tracker.db.")
        return

    print("=== FACULTY ACTIVITY & WORKLOAD ANALYTICS SUMMARY ===")
    print(f"Total Valid Records : {len(df)}")
    print(f"Total Logged Hours  : {df['duration_hours'].sum():.2f} hrs")
    print(f"Active Faculty      : {df['email'].nunique()}")
    print(f"Active Dates        : {df['date'].nunique()}")

    print("\n--- Hours by Work Type ---")
    print(df.groupby("work_type_clean")["duration_hours"].sum().sort_values(ascending=False).round(2))

    print("\n--- Hours by Activity Type ---")
    print(df.groupby("type_clean")["duration_hours"].sum().sort_values(ascending=False).round(2))

    print("\n--- Hours by Course ---")
    print(df.groupby("course_clean")["duration_hours"].sum().sort_values(ascending=False).round(2))

    print("\n--- Top Faculty by Hours ---")
    print(df.groupby("faculty_name")["duration_hours"].sum().sort_values(ascending=False).round(2))

    sns.set_theme(style="whitegrid")

    # 1. Activity Type Chart
    plt.figure(figsize=(8.5, 4.8))
    act_data = df.groupby("type_clean")["duration_hours"].sum().sort_values(ascending=False)
    sns.barplot(x=act_data.values, y=act_data.index)
    plt.title("Total Hours by Activity Type")
    plt.xlabel("Hours")
    plt.ylabel("Activity Type")
    plt.tight_layout()
    plt.savefig("eda_activity_hours.png", dpi=300)
    plt.close()

    # 2. Course-wise Chart
    plt.figure(figsize=(8.5, 4.5))
    course_data = df.groupby("course_clean")["duration_hours"].sum().sort_values(ascending=False)
    sns.barplot(x=course_data.index, y=course_data.values)
    plt.title("Total Hours by Course")
    plt.xlabel("Course")
    plt.ylabel("Hours")
    plt.tight_layout()
    plt.savefig("eda_course_hours.png", dpi=300)
    plt.close()

    # 3. Daily Trend Chart
    daily_data = df.dropna(subset=["date"]).groupby("date")["duration_hours"].sum().sort_index()
    if not daily_data.empty:
        plt.figure(figsize=(9.5, 4.5))
        plt.plot(daily_data.index, daily_data.values, marker="o")
        plt.title("Daily Logged Hours Trend")
        plt.xlabel("Date")
        plt.ylabel("Hours")
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.savefig("eda_daily_trend.png", dpi=300)
        plt.close()

    print("\nSaved charts: eda_activity_hours.png, eda_course_hours.png, eda_daily_trend.png")


if __name__ == "__main__":
    cleaned_df = load_and_clean_data()
    run_analysis(cleaned_df)