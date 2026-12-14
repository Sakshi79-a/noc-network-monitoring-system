"""Initial dataset profiler. This is an investigation utility, not the production pipeline."""
from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd


def profile(kpi_path: Path, cells_path: Path, maintenance_path: Path) -> None:
    kpi = pd.read_csv(kpi_path)
    cells = pd.read_csv(cells_path)
    maintenance = pd.read_csv(maintenance_path)

    required_kpi = {
        "ingest_seq", "ts", "cell_id", "dl_bytes_total", "prb_util",
        "rrc_conn", "drop_calls", "call_attempts", "avail_sec"
    }
    missing_columns = required_kpi - set(kpi.columns)
    if missing_columns:
        raise ValueError(f"KPI file is missing columns: {sorted(missing_columns)}")

    kpi["ts_parsed"] = pd.to_datetime(kpi["ts"], utc=True, errors="coerce")
    if kpi["ts_parsed"].isna().any():
        print(f"WARNING: {int(kpi['ts_parsed'].isna().sum())} invalid timestamps")

    expected_intervals = 576
    expected_slots = len(cells) * expected_intervals
    unique_slots = kpi[["cell_id", "ts"]].drop_duplicates().shape[0]
    duplicate_excess = len(kpi) - unique_slots

    print("\n=== FILE SHAPES ===")
    print(f"KPI rows:         {len(kpi):,}")
    print(f"Cells:            {len(cells):,}")
    print(f"Maintenance rows: {len(maintenance):,}")

    print("\n=== KPI TIME RANGE ===")
    print(f"First: {kpi['ts_parsed'].min()}")
    print(f"Last:  {kpi['ts_parsed'].max()}")
    print(f"Unique timestamps: {kpi['ts_parsed'].nunique():,}")

    print("\n=== DUPLICATES AND COVERAGE ===")
    print(f"Expected cell-time slots: {expected_slots:,}")
    print(f"Unique observed cell-time slots: {unique_slots:,}")
    print(f"Duplicate excess rows: {duplicate_excess:,}")
    print(f"Missing slots versus full 48h grid: {expected_slots - unique_slots:,}")
    print("Duplicate key examples:")
    dup = kpi[kpi.duplicated(["cell_id", "ts"], keep=False)]
    if dup.empty:
        print("  None")
    else:
        print(dup.sort_values(["cell_id", "ts", "ingest_seq"]).head(12).to_string(index=False))

    print("\n=== ARRIVAL ORDER / LATENESS CHECK ===")
    arrival = kpi.sort_values("ingest_seq")
    print(f"ingest_seq unique: {arrival['ingest_seq'].is_unique}")
    print(f"ingest_seq increasing after sort: {arrival['ingest_seq'].is_monotonic_increasing}")
    max_event_seen = arrival["ts_parsed"].cummax()
    lag_minutes = (max_event_seen - arrival["ts_parsed"]).dt.total_seconds() / 60
    print(f"Max event-time lag behind latest seen event: {lag_minutes.max():.1f} minutes")
    print(f"Rows arriving behind latest seen event: {(lag_minutes > 0).sum():,}")
    print(f"Rows more than 120 minutes behind: {(lag_minutes > 120).sum():,}")

    print("\n=== COLUMN QUALITY ===")
    print("Missing values:")
    print(kpi.isna().sum().to_string())
    print(f"PRB min/max: {kpi['prb_util'].min()} / {kpi['prb_util'].max()}")
    print(f"PRB outside 0..100: {((kpi['prb_util'] < 0) | (kpi['prb_util'] > 100)).sum():,}")
    print("avail_sec values (value: count):")
    print(kpi["avail_sec"].value_counts().sort_index().to_string())

    print("\n=== CELL INVENTORY ===")
    print(f"Unique inventory cells: {cells['cell_id'].nunique():,}")
    print(f"Unique KPI cells: {kpi['cell_id'].nunique():,}")
    print(f"Unknown KPI cell IDs: {len(set(kpi['cell_id']) - set(cells['cell_id'])):,}")
    print(f"Decommissioned inventory rows: {(cells['status'].astype(str).str.lower() == 'decommissioned').sum():,}")
    print("Vendors:")
    print(cells["vendor"].value_counts().to_string())
    print("Cells per site (distribution):")
    print(cells.groupby("site_id")["cell_id"].count().value_counts().sort_index().to_string())

    print("\n=== MAINTENANCE ===")
    print(f"Maintenance windows: {len(maintenance):,}")
    print(f"Sites with maintenance: {maintenance['site_id'].nunique():,}")
    print("NOTE: maintenance timestamps are labelled IST; KPI timestamps are parsed as UTC.")
    print("Convert maintenance IST to UTC before comparing event times.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Profile the supplied NOC datasets.")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args()

    profile(
        args.data_dir / "kpi_5min.csv",
        args.data_dir / "cells.csv",
        args.data_dir / "maintenance.csv",
    )


if __name__ == "__main__":
    main()
