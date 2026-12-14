import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"

CSV_PATH = DATA_DIR / "kpi_late.csv"
DB_PATH = OUTPUT_DIR / "clean_readings.db"

BATCH_SIZE = 2000


def process_row(row):
    return (
        row["cell_id"],
        row["ts"],
        int(row["ingest_seq"]),
        int(row["dl_bytes_total"]),
        float(row["prb_util"]) if row["prb_util"].strip() else None,
        int(row["rrc_conn"]),
        int(row["drop_calls"]),
        int(row["call_attempts"]),
        int(row["avail_sec"]),
    )


insert_query = """
    INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(cell_id, ts)
    DO UPDATE SET
        ingest_seq = excluded.ingest_seq,
        dl_bytes_total = excluded.dl_bytes_total,
        prb_util = excluded.prb_util,
        rrc_conn = excluded.rrc_conn,
        drop_calls = excluded.drop_calls,
        call_attempts = excluded.call_attempts,
        avail_sec = excluded.avail_sec
    WHERE excluded.ingest_seq > readings.ingest_seq
"""


def apply_late_rows():
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"Late dataset not found: {CSV_PATH}")

    if not DB_PATH.exists():
        raise FileNotFoundError(
            "Existing database not found. Run the original pipeline first."
        )

    conn = sqlite3.connect(DB_PATH)

    before_count = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

    total_rows = 0
    changed_rows = 0
    batch = []

    with open(CSV_PATH, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            total_rows += 1
            batch.append(process_row(row))

            if len(batch) >= BATCH_SIZE:
                before_changes = conn.total_changes
                conn.executemany(insert_query, batch)
                changed_rows += conn.total_changes - before_changes
                conn.commit()
                batch.clear()

        if batch:
            before_changes = conn.total_changes
            conn.executemany(insert_query, batch)
            changed_rows += conn.total_changes - before_changes
            conn.commit()

    after_count = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

    print("\n========== LATE DATA RESULTS ==========")
    print(f"Late rows read: {total_rows}")
    print(f"Rows inserted or replaced: {changed_rows}")
    print(f"Readings before change: {before_count}")
    print(f"Readings after change: {after_count}")
    print("=======================================")

    conn.close()


if __name__ == "__main__":
    apply_late_rows()
