import csv
import sqlite3
import time
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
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


def create_database():
    OUTPUT_DIR.mkdir(exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS readings (
            cell_id TEXT NOT NULL,
            ts TEXT NOT NULL,
            ingest_seq INTEGER NOT NULL,
            dl_bytes_total INTEGER NOT NULL,
            prb_util REAL,
            rrc_conn INTEGER NOT NULL,
            drop_calls INTEGER NOT NULL,
            call_attempts INTEGER NOT NULL,
            avail_sec INTEGER NOT NULL,
            PRIMARY KEY (cell_id, ts)
        )
    """)

    conn.commit()
    return conn


def run_pipeline(workers):

    csv_path = DATA_DIR / "kpi_5min.csv"

    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset not found: {csv_path}")

    conn = create_database()

    # Start each benchmark with an empty readings table
    conn.execute("DELETE FROM readings")
    conn.commit()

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

    total_rows = 0
    accepted_rows = 0
    late_rows = 0
    rejected_late_rows = 0
    max_lag_minutes = 0
    max_seen_ts = None
    batch = []

    start_time = time.perf_counter()

    print(f"\nStarting pipeline with {workers} worker(s)...")

    with ThreadPoolExecutor(max_workers=workers) as executor:
        with open(csv_path, "r", newline="", encoding="utf-8") as file:

            reader = csv.DictReader(file)

            for row in reader:

                total_rows += 1

                event_time = datetime.fromisoformat(row["ts"].replace("Z", "+00:00"))

                if max_seen_ts is not None and event_time < max_seen_ts:
                    lag = (max_seen_ts - event_time).total_seconds() / 60

                    late_rows += 1
                    max_lag_minutes = max(max_lag_minutes, lag)

                    if lag > 120:
                        rejected_late_rows += 1
                        continue

                if max_seen_ts is None or event_time > max_seen_ts:
                    max_seen_ts = event_time

                accepted_rows += 1
                batch.append(row)

                if len(batch) >= BATCH_SIZE:
                    processed = list(executor.map(process_row, batch))
                    conn.executemany(insert_query, processed)
                    conn.commit()
                    batch.clear()

            if batch:
                processed = list(executor.map(process_row, batch))
                conn.executemany(insert_query, processed)
                conn.commit()

    elapsed = time.perf_counter() - start_time

    clean_count = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

    duplicate_count = accepted_rows - clean_count
    rows_per_second = total_rows / elapsed

    print("\n========== PIPELINE RESULTS ==========")
    print(f"Workers used: {workers}")
    print(f"Raw readings: {total_rows}")
    print(f"Clean readings: {clean_count}")
    print(f"Duplicates removed: {duplicate_count}")
    print(f"Late-arriving readings: {late_rows}")
    print(f"Maximum observed lateness: {max_lag_minutes:.2f} minutes")
    print(f"Time taken: {elapsed:.2f} seconds")
    print(f"Processing speed: {rows_per_second:.2f} rows/second")
    print("======================================")
    print(f"Accepted readings: {accepted_rows}")
    print(f"Rejected readings (>120 min late): {rejected_late_rows}")

    conn.close()

    return {"workers": workers, "elapsed": elapsed, "rows_per_second": rows_per_second}


if __name__ == "__main__":

    results = []

    results.append(run_pipeline(workers=1))
    results.append(run_pipeline(workers=4))

    print("\n========== PERFORMANCE COMPARISON ==========")

    for result in results:
        print(
            f"{result['workers']} worker(s): "
            f"{result['rows_per_second']:.2f} rows/second"
        )

    print("============================================")
