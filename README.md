# NOC Network Monitoring

Receipt: **PASTE THE COMPANY-PROVIDED RECEIPT HERE BEFORE SUBMISSION**

## Project status

Initial dataset investigation. The production streaming pipeline, analytics, API and console are not implemented yet.

## Local setup

1. Create and activate a virtual environment.
2. Install dependencies: `pip install -r requirements.txt`
3. Put the supplied files in `data/`:
   - `kpi_5min.csv`
   - `cells.csv`
   - `maintenance.csv`
4. Run the initial profiler:

   `python -m pipeline.profile_data`

## Data handling

The supplied CSV files are excluded from Git by `.gitignore`. Confirm the company's data-sharing rules before publishing any supplied data.

## Findings

To be completed after profiling and comparison with the supplied data dictionary.

## Performance

To be completed after the streaming pipeline is implemented. Report measured rows/second for one worker and four workers using the same machine and input.

## Scope and limitations

To be completed honestly before submission.
