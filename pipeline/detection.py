import sqlite3
import json
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"
DB_PATH = OUTPUT_DIR / "clean_readings.db"

HANDOVER_REF = "NOC-6765"
INTERVAL_MINUTES = 5
MIN_SLEEPING_RUN = 6  # 6 intervals = 30 minutes


def save_json(filename, data):
    data["handover_ref"] = HANDOVER_REF

    with open(OUTPUT_DIR / filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, default=str)


def detect_incidents(readings, cells, maintenance):

    # Only avail_sec == 0 means down.
    down = readings[readings["avail_sec"] == 0].copy()

    cell_site = cells.set_index("cell_id")["site_id"].to_dict()

    incidents = []

    # Find consecutive down intervals for each cell.
    for cell_id, group in down.groupby("cell_id"):

        group = group.sort_values("ts").reset_index(drop=True)

        run_start = None
        previous_time = None
        run_count = 0

        for timestamp in group["ts"]:

            if (
                previous_time is not None
                and (timestamp - previous_time).total_seconds() != INTERVAL_MINUTES * 60
            ):
                if run_count >= 2:
                    incidents.append(
                        {
                            "cell_id": cell_id,
                            "site_id": cell_site.get(cell_id),
                            "start": run_start,
                            "end": previous_time,
                            "down_intervals": run_count,
                        }
                    )

                run_start = None
                run_count = 0

            if run_start is None:
                run_start = timestamp

            run_count += 1
            previous_time = timestamp

        # Save final run
        if run_count >= 2:
            incidents.append(
                {
                    "cell_id": cell_id,
                    "site_id": cell_site.get(cell_id),
                    "start": run_start,
                    "end": previous_time,
                    "down_intervals": run_count,
                }
            )

    # Merge overlapping incidents belonging to the same site.
    merged = []

    for site_id, group in (
        pd.DataFrame(incidents).groupby("site_id") if incidents else []
    ):

        group = group.sort_values("start")

        current = None

        for _, incident in group.iterrows():

            if current is None:
                current = incident.to_dict()
                current["cells"] = [incident["cell_id"]]

            elif incident["start"] <= current["end"]:

                current["end"] = max(current["end"], incident["end"])
                current["down_intervals"] = max(
                    current["down_intervals"], incident["down_intervals"]
                )

                if incident["cell_id"] not in current["cells"]:
                    current["cells"].append(incident["cell_id"])

            else:
                merged.append(current)

                current = incident.to_dict()
                current["cells"] = [incident["cell_id"]]

        if current is not None:
            merged.append(current)

    # Convert maintenance times from IST to UTC.
    maintenance = maintenance.copy()

    for col in ["start_ist", "end_ist"]:
        maintenance[col] = (
            pd.to_datetime(maintenance[col])
            .dt.tz_localize("Asia/Kolkata")
            .dt.tz_convert("UTC")
        )

    # Classify incidents.
    unplanned = []

    for incident in merged:

        site_windows = maintenance[maintenance["site_id"] == incident["site_id"]]

        planned = False

        for _, window in site_windows.iterrows():

            if (
                incident["start"] >= window["start_ist"]
                and incident["end"] <= window["end_ist"]
            ):
                planned = True
                break

        incident["planned"] = planned

        if not planned:
            unplanned.append(incident)

    return merged, unplanned


def detect_sleeping_cells(readings, cells):

    readings = readings.copy()

    # Calculate traffic from cumulative counter.
    readings = readings.sort_values(["cell_id", "ts"])

    readings["traffic_bytes"] = readings.groupby("cell_id")["dl_bytes_total"].transform(
        lambda x: x.diff().where(x.diff() >= 0, x)
    )

    # First reading per cell contributes zero.
    readings["traffic_bytes"] = readings["traffic_bytes"].fillna(0)

    readings["date"] = readings["ts"].dt.date

    # Same time-of-day slot for both days.
    readings["slot"] = readings["ts"].dt.hour * 12 + readings["ts"].dt.minute // 5

    days = sorted(readings["date"].unique())

    if len(days) < 2:
        return []

    day1 = readings[readings["date"] == days[0]].copy()
    day2 = readings[readings["date"] == days[1]].copy()

    # Exclude decommissioned cells.
    active_cells = cells[
        cells["decommissioned_at"].isna()
        & ~cells["status"]
        .astype(str)
        .str.lower()
        .str.contains("decommission", na=False)
    ]["cell_id"].tolist()

    day1 = day1[day1["cell_id"].isin(active_cells)]
    day2 = day2[day2["cell_id"].isin(active_cells)]

    # Historical traffic by cell and time slot.
    historical = day1.set_index(["cell_id", "slot"])["traffic_bytes"].to_dict()

    suspects = []

    for cell_id, group in day2.groupby("cell_id"):

        group = group.sort_values("ts").reset_index(drop=True)

        run = []

        for _, row in group.iterrows():

            previous_traffic = historical.get((cell_id, row["slot"]), 0)

            is_sleeping = (
                row["avail_sec"] > 0
                and row["traffic_bytes"] == 0
                and previous_traffic > 0
            )

            if is_sleeping:
                run.append(row)
            else:
                run = []

            if len(run) >= MIN_SLEEPING_RUN:

                suspects.append(
                    {
                        "cell_id": cell_id,
                        "start": run[0]["ts"],
                        "end": run[-1]["ts"],
                        "zero_traffic_intervals": len(run),
                        "historical_traffic_bytes": int(
                            sum(
                                historical.get((cell_id, item["slot"]), 0)
                                for item in run
                            )
                        ),
                        "evidence": (
                            "Available with zero traffic for at least "
                            "30 minutes; same time slots carried traffic "
                            "on day 1."
                        ),
                    }
                )

                break

    return suspects


def main():

    OUTPUT_DIR.mkdir(exist_ok=True)

    conn = sqlite3.connect(DB_PATH)

    readings = pd.read_sql_query("SELECT * FROM readings", conn, parse_dates=["ts"])

    conn.close()

    cells = pd.read_csv(DATA_DIR / "cells.csv")

    maintenance = pd.read_csv(DATA_DIR / "maintenance.csv")

    merged, unplanned = detect_incidents(readings, cells, maintenance)

    sleeping = detect_sleeping_cells(readings, cells)

    # Save incident report.
    save_json(
        "incidents.json",
        {
            "total_site_incidents": len(merged),
            "unplanned_incidents": len(unplanned),
            "incidents": [
                {
                    "site_id": x["site_id"],
                    "start": x["start"],
                    "end": x["end"],
                    "cells": x["cells"],
                    "planned": x["planned"],
                }
                for x in merged
            ],
        },
    )

    # Save sleeping cell evidence.
    save_json(
        "sleeping_cells.json", {"total_suspects": len(sleeping), "suspects": sleeping}
    )

    # Update existing answers.
    answers_path = OUTPUT_DIR / "answers.json"

    if answers_path.exists():
        with open(answers_path, encoding="utf-8") as f:
            answers = json.load(f)
    else:
        answers = {}

    answers["handover_ref"] = HANDOVER_REF
    answers["A3_unplanned_incidents"] = len(unplanned)
    answers["A5_sleeping_cells"] = [x["cell_id"] for x in sleeping]

    with open(answers_path, "w", encoding="utf-8") as f:
        json.dump(answers, f, indent=4, default=str)

    print("\n========== DETECTION RESULTS ==========")
    print(f"Site incidents: {len(merged)}")
    print(f"Unplanned incidents (A3): {len(unplanned)}")
    print(f"Sleeping cell suspects (A5): {len(sleeping)}")

    for suspect in sleeping:
        print(
            f"{suspect['cell_id']}: "
            f"{suspect['zero_traffic_intervals']} zero-traffic intervals"
        )

    print("\nReports saved in output/")
    print("=======================================")


if __name__ == "__main__":
    main()
