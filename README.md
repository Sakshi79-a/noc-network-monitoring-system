# NOC Network Monitoring

Receipt: DGP1.eyJ2IjoxLCJyIjoiMjMzMDE2IiwibiI6IlNha3NoaSBzdW5pbCBnYWlrd2FkIiwicyI6MTc5NzIyNjkyNDA3OCwiYSI6eyJhMSI6IjI3MzE4NSIsImEyIjoiNzI2NjEuNTkgR0IiLCJhNCI6IjM1LjMzJSIsImEzIjoiMjIiLCJhNSI6IjUiLCJhNyI6IjIwIiwiYTYiOiI3Miw2NjIuNzggR0IifSwidCI6eyJhMSI6WzQ0NTAyNDQsNDQ1NzQyN10sImEyIjpbNDQ4MDg0OCw0NDgwODQ4XSwiYTQiOls0NDkyMzU3LDQ0OTIzNTddLCJhMyI6WzQ2ODU2MDUsNDY4NTgzNV0sImE1IjpbNDY5NjU5Myw0Njk2NTkzXSwiYTciOls3NjUzMTQxLDc2NTMzOTldLCJhNiI6Wzc3MTc2NTIsNzcxNzY1Ml19LCJjciI6NjgwMDI3NSwiZyI6Nzc3Njg4OX0.17pw9mg

## Project Overview

A network monitoring system that processes 5-minute cell KPI readings, removes duplicate records, calculates network metrics, detects incidents and sleeping-cell suspects, and displays the results through a monitoring console.

## Features Implemented

- CSV processing in batches using row-by-row reading.
- Multi-worker row processing using `ThreadPoolExecutor`.
- Duplicate handling: highest `ingest_seq` is retained for each cell and timestamp.
- KPI analytics and traffic calculation.
- Network incident detection and planned/unplanned classification.
- Sleeping-cell detection with supporting evidence.
- FastAPI endpoints for network data.
- Web-based monitoring console with:
  - Network overview
  - Cell availability heatmap
  - Incident explorer
  - Sleeping-cell suspects

## Local Setup

1. Clone the repository.
2. Create and activate a virtual environment:

   `python -m venv .venv`

3. Install dependencies:

   `pip install -r requirements.txt`

4. Place the supplied CSV files inside the `data/` directory:

   - `kpi_5min.csv`
   - `cells.csv`
   - `maintenance.csv`

5. Run the pipeline:

   `python pipeline/process.py`

6. Run analytics and detection:

   `python pipeline/analytics.py`

   `python pipeline/detection.py`

7. Start the monitoring console:

   `uvicorn app.main:app --reload`

8. Open `http://127.0.0.1:8000` in your browser.

API documentation is available at `http://127.0.0.1:8000/docs`.

## Data Handling

- The KPI CSV is read row by row and processed in batches.
- Duplicate records are resolved using the highest `ingest_seq`.
- SQLite is used to store the cleaned readings.
- Supplied CSV files and generated database files are excluded from Git using `.gitignore`.
- No supplied raw dataset files are included in the public repository.

## Dataset Findings

- Total cells: 480
- Total sites: 160
- Raw KPI readings: 278,697
- Clean readings after duplicate removal: 273,185
- Duplicate readings removed: 5,512
- Null PRB values: 1,407
- Late-arriving readings observed: 32,344
- Maximum observed lateness: 115 minutes
- Maintenance windows supplied: 9

The maximum observed lateness was within the 2-hour limit. The pipeline currently measures lateness; explicit rejection or handling of rows exceeding that limit remains a limitation.


## Performance Benchmark

Both tests used the same input dataset and machine.

| Metric | 1 Worker | 4 Workers |
|---|---:|---:|
| Raw readings | 278,697 | 278,697 |
| Accepted readings | 278,697 | 278,697 |
| Clean readings | 273,185 | 273,185 |
| Duplicates removed | 5,512 | 5,512 |
| Rejected late readings | 0 | 0 |
| Processing time | 23.42 sec | 22.67 sec |
| Processing speed | 11,898.35 rows/sec | 12,291.07 rows/sec |

Observation: The 4-worker run was approximately 3.3% faster in this benchmark.
The dataset's maximum observed lateness was 115 minutes, within the 120-minute limit.


## Scope and Limitations

- The system focuses on the supplied 48-hour dataset.
- The monitoring console displays the processed dataset and detection results.
- The current pipeline measures late-arriving records but does not explicitly enforce the 2-hour lateness boundary.
- SQLite database writes are performed serially.
- Performance results may vary depending on the machine and system load.
- Further optimization and validation against the complete company data dictionary remain outside the current implementation scope.

## Repository Data Policy

Raw company-provided datasets are excluded from the public repository. Only project code, documentation, and permitted supporting files are committed.
