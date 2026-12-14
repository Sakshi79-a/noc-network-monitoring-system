import sqlite3
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "output" / "clean_readings.db"
OUTPUT_PATH = BASE_DIR / "output" / "answers.json"

HANDOVER_REF = "NOC-6765"


def calculate_answers():

    conn = sqlite3.connect(DB_PATH)

    # A1: Number of clean readings after duplicate removal
    clean_readings = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

    # A4: Mean PRB percentage.
    # SQLite AVG automatically ignores NULL values.
    mean_prb = conn.execute("SELECT AVG(prb_util) FROM readings").fetchone()[0]

    # A2: Calculate traffic using the cumulative counter.
    # First reading per cell contributes zero.
    # Counter resets contribute the current counter value.
    traffic_query = """
        WITH ordered AS (
            SELECT
                cell_id,
                ts,
                dl_bytes_total,
                LAG(dl_bytes_total) OVER (
                    PARTITION BY cell_id
                    ORDER BY ts
                ) AS previous_counter
            FROM readings
        )
        SELECT COALESCE(
            SUM(
                CASE
                    WHEN previous_counter IS NULL THEN 0
                    WHEN dl_bytes_total >= previous_counter
                        THEN dl_bytes_total - previous_counter
                    ELSE dl_bytes_total
                END
            ),
            0
        )
        FROM ordered
    """

    total_bytes = conn.execute(traffic_query).fetchone()[0]

    # Convert bytes into decimal GB
    total_traffic_gb = total_bytes / 1_000_000_000

    conn.close()

    answers = {
        "handover_ref": HANDOVER_REF,
        "A1_clean_readings": clean_readings,
        "A2_total_traffic_gb": round(total_traffic_gb, 2),
        "A4_mean_prb_percent": round(mean_prb, 2) if mean_prb is not None else None,
    }

    OUTPUT_PATH.parent.mkdir(exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(answers, file, indent=4)

    print("\n========== ANALYTICS RESULTS ==========")
    print(f"A1 - Clean readings: {clean_readings}")
    print(f"A2 - Total traffic: {total_traffic_gb:.2f} GB")
    print(f"A4 - Mean PRB: {mean_prb:.2f}%")
    print(f"Saved answers to: {OUTPUT_PATH}")
    print("=======================================")

    return answers


if __name__ == "__main__":
    calculate_answers()
