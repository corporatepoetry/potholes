#!/usr/bin/env bash
# Rebuilds stl_potholes.db end-to-end, then regenerates the reporting-rates map.
#
# Note: the `neighborhoods` table is populated manually and is NOT covered by
# this pipeline. ACS step needs CENSUS_API_KEY (a fallback key is inlined in
# import_neighborhood_census_data.py).
set -euo pipefail
cd "$(dirname "$0")"

PY=.venv/bin/python

echo "== 1/6 Downloading CSB bulk export -> potholes.csv =="
"$PY" main.py

echo "== 2/6 Importing potholes.csv -> potholes table (indexes + repair_days) =="
"$PY" import_potholes.py

echo "== 3/6 Downloading Census tracts, roads, and ACS demographics =="
"$PY" import_neighborhood_census_data.py

echo "== 4/6 Linking reports to census tracts (potholes.tract_geoid) =="
"$PY" link_potholes_to_tracts.py

echo "== 5/6 Generating stl_reporting_rates_map.html =="
"$PY" map_reporting_rates.py

echo "== 6/6 Generating analysis_report.md =="
"$PY" generate_reports.py

echo "Done. Open stl_reporting_rates_map.html in a browser; see analysis_report.md for stats."
