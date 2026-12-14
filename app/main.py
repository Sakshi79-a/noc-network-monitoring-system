import sqlite3
import json
import pandas as pd

from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "output" / "clean_readings.db"
OUTPUT_DIR = BASE_DIR / "output"
DATA_DIR = BASE_DIR / "data"

HANDOVER_REF = "NOC-6765"

app = FastAPI(title="Network Operations Monitoring")

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

templates = Jinja2Templates(directory=BASE_DIR / "templates")


def read_json(filename):
    path = OUTPUT_DIR / filename

    if not path.exists():
        return {}

    with open(path, encoding="utf-8") as file:
        return json.load(file)


def get_connection():
    return sqlite3.connect(DB_PATH)


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )


@app.get("/api/summary")
def summary():

    conn = get_connection()

    readings = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]

    mean_prb = conn.execute("SELECT AVG(prb_util) FROM readings").fetchone()[0]

    total_cells = pd.read_csv(DATA_DIR / "cells.csv")["cell_id"].nunique()

    answers = read_json("answers.json")

    incidents = read_json("incidents.json")
    sleeping = read_json("sleeping_cells.json")

    conn.close()

    return {
        "handover_ref": HANDOVER_REF,
        "total_cells": total_cells,
        "clean_readings": readings,
        "mean_prb": round(mean_prb, 2) if mean_prb is not None else None,
        "unplanned_incidents": incidents.get("unplanned_incidents", 0),
        "sleeping_cells": sleeping.get("total_suspects", 0),
        "total_traffic_gb": answers.get("A2_total_traffic_gb", 0),
    }


@app.get("/api/incidents")
def incidents():
    return read_json("incidents.json") | {"handover_ref": HANDOVER_REF}


@app.get("/api/sleeping-cells")
def sleeping_cells():
    return read_json("sleeping_cells.json") | {"handover_ref": HANDOVER_REF}


@app.get("/api/answers")
def answers():
    return read_json("answers.json") | {"handover_ref": HANDOVER_REF}


@app.get("/api/heatmap")
def heatmap():

    conn = get_connection()

    rows = conn.execute("""
        SELECT cell_id, ts, avail_sec
        FROM readings
        ORDER BY cell_id, ts
    """).fetchall()

    conn.close()

    cells = pd.read_csv(DATA_DIR / "cells.csv")

    timestamps = sorted({row[1] for row in rows})

    data = {}

    for cell in cells["cell_id"]:
        data[cell] = {}

    for cell_id, timestamp, avail_sec in rows:
        data[cell_id][timestamp] = "down" if avail_sec == 0 else "available"

    return {
        "handover_ref": HANDOVER_REF,
        "timestamps": timestamps,
        "cells": [
            {
                "cell_id": cell,
                "readings": [data[cell].get(ts, "missing") for ts in timestamps],
            }
            for cell in cells["cell_id"]
        ],
    }
