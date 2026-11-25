# St. Louis Pothole Reporting Analysis

Analysis of ~75,000 pothole service requests reported to the City of St. Louis
Citizens' Service Bureau (CSB) between 2008 and 2026, joined to Census tract
geography, road network length, and ACS socioeconomic data — including a
choropleth explorer for reporting rates and potential *underreporting* by tract.

Everything lives in a single SQLite database, `stl_potholes.db`.

---

## Data sources

### `potholes.csv`

Filtered extract of the City's CSB service-request bulk export (one CSV per
year inside `csb.zip`, all request types). `main.py` keeps only rows whose
`PROBLEMCODE`/`DESCRIPTION` contains "pothole" (`Potholes - Resid'l`,
`Potholes - Major St`, `Potholes - Alley`) and appends a `source_file` column
naming the yearly CSV each row came from. 75,242 rows, covering
**2008-09-08 → 2026-11-19**. `SRX`/`SRY` are Web-Mercator meters (**EPSG:3857**).

- **Source:** City of St. Louis — <https://www.stlouis-mo.gov/data/upload/data-files/csb.zip>
  (weekly-updated bulk export; the underlying ArcGIS FeatureServer caps
  responses at 1,500 rows, which is why the bulk file is used)

### `stl_tracts_shp/`

TIGER/Line 2023 tract shapefile for Missouri (state FIPS 29), filtered to
`COUNTYFP = 510` (St. Louis City = county-equivalent FIPS 29510) →
**104 tracts**. NAD83 lat/lon (**EPSG:4269**). Polygons are used for the
point-in-polygon link and map rendering; only attributes are stored in the DB.

- **Source:** U.S. Census Bureau — <https://www2.census.gov/geo/tiger/TIGER2023/TRACT/tl_2023_29_tract.zip>

### `stl_roads_shp/`

TIGER/Line 2023 road edges for St. Louis City → **7,300 segments**.
Attributes + per-segment `length_miles` (EPSG:2815) are stored in the DB;
geometries stay on disk.

- **Source:** U.S. Census Bureau — <https://www2.census.gov/geo/tiger/TIGER2023/ROADS/tl_2023_29510_roads.zip>

### `stl_acs_demographics` (table)

**2022 ACS 5-Year** estimates per tract: total population, median household
income, poverty, race, vehicle availability, and internet subscription
(variable list below).

- **Source:** U.S. Census Bureau API — <https://api.census.gov/data/2022/acs/acs5>
  (requires a free key: <https://api.census.gov/data/key_signup.html>)

### `neighborhoods` (table)

79 official St. Louis neighborhoods with a `north_of_delmar` flag for the
"Delmar Divide" EJ corridor analysis. Populated manually — no import script in
this repo produces it.

- **Source:** City of St. Louis neighborhood list

### ACS variables pulled

| Variable | Column | Meaning |
|---|---|---|
| B01003_001E | `total_pop` | Total population |
| B19013_001E | `median_hh_income` | Median household income ($) |
| B17001_001E / _002E | `poverty_universe` / `below_poverty` | Poverty universe / below poverty line |
| B03002_001E / _003E | `race_universe` / `non_hispanic_white` | Race universe / non-Hispanic white |
| B08201_001E / _002E | `hh_vehicles_universe` / `zero_vehicle_hh` | Households / households with no vehicle |
| B28002_001E / _013E | `hh_internet_universe` / `no_internet_hh` | Households / households with no internet access |

---

## Database schema (`stl_potholes.db`)

### `potholes` — 75,242 rows
All raw CSB fields plus two derived columns.

| Column | Type | Notes |
|---|---|---|
| `REQUESTID` | INTEGER | CSB request ID — **not unique** in this dataset (71,844 distinct values) |
| `DATETIMEINIT`, `DATETIMECLOSED`, `DATECANCELLED`, `PRJCOMPLETEDATE` | TIMESTAMP | Report/close/cancel/projected-completion dates. **`PRJCOMPLETEDATE` contains a `1900-01-01` sentinel** and future (scheduled) dates — filter it for analysis |
| `PROBLEMCODE` | TEXT | Request type: `Potholes - Residnl`, `Potholes - Major St`, `Potholes - Alley` (+2 rows with `Resid'l` spelling) |
| `DESCRIPTION` | TEXT | Same domain as `PROBLEMCODE` — the two mirror each other in this extract |
| `PLAIN_ENGLISH_NAME_FOR_PROBLEMCODE` | TEXT | Readable label, e.g. `Pothole in a major/arterial street`; frequently blank |
| `PROBLEMSID` | INTEGER | Numeric problem-type ID (322/323/324/372) matching `PROBLEMCODE` |
| `CALLERTYPE` | TEXT | Report channel: `WEB`, `PHONE`, `EMAIL`, `NSO` (city staff), `INTERNAL`, `CHAT`, `TWITTER`, `ALD LTR`/`CSB LTR` (letters), `CSB VCML` (voicemail), `SEECLKFX`, `DEPT_REF`, `SLRP`, `OTHER`, `INDETERMINATE`, station/office codes |
| `STATUS` | TEXT | Workflow state: `CLOSED` (majority), `NEW`, `Pending`, `Disptch`, `CANCEL`/`Cancel`, `WEB` |
| `WARD` | TEXT | Aldermanic ward `01`–`28` (zero-padded text; some NULLs) |
| `CITY` | TEXT | Almost always `St. Louis`; a few junk values (`38`, `Baden`) |
| `PROBADDRESS` | TEXT | Street address of the reported problem |
| `PROBADDTYPE` | TEXT | Address-type code: `A` or `B` |
| `PROBZIP` | TEXT | ZIP code of the problem location |
| `SUBMITTO` | TEXT | Department the request was routed to — mostly `STREET DIVISION, 514`/`STREET DEPT, 510`; some `MODOT`, `WATER DIV`, `TRAFFIC DIVISION`, etc. |
| `PUBLICRESOLUTION` | TEXT | Free-text outcome: `work completed`, `asphalted`, `repairs made`, `no problem found`, `referred to ...`, etc. |
| `DATEINVTDONE` | TEXT | Investigation-completed date — **stored as TEXT** (not in the import's parse list); cast in queries if needed |
| `GROUP`, `PARENT_NODE`/`PARENT_ID`, `GRANDPARENT_NODE`/`GRANDPARENT_ID` | mixed | CSB problem taxonomy — constant here: `Right of Way Issues` → `Right of Way Repair` (IDs 1187/1189) |
| `EXPLANATION` | REAL | Always NULL in this extract |
| `SRX`, `SRY` | REAL | **EPSG:3857** (Web Mercator) coordinates, not lon/lat |
| `NEIGHBORHOOD` | REAL | Neighborhood number stored as float — `CAST(NEIGHBORHOOD AS INTEGER)` to join |
| `source_file` | TEXT | Yearly CSV this row came from (e.g. `2008.csv`) |
| `repair_days` | REAL | `(DATETIMECLOSED − DATETIMEINIT)` in days; may be negative/NULL |
| `tract_geoid` | TEXT | Census tract GEOID from spatial join — **74,211 of 74,269 geocoded rows matched** |

Indexes: `idx_neighborhood`, `idx_problemcode`, `idx_callertype`, `idx_tract_geoid`.

### `neighborhoods` — 79 rows
`neighborhood_id` (PK), `neighborhood_name`, `north_of_delmar` (1 = North St. Louis / Delmar Divide corridor, 0 = Central/South).

### `stl_census_tracts_geo` — 104 rows
TIGER tract attributes: `GEOID` (join key), `NAME`, `NAMELSAD`, `ALAND`, `AWATER`, `INTPTLAT`, `INTPTLON`, plus FIPS/MTFCC fields. No geometry column (polygons live in `stl_tracts_shp/`).

### `stl_roads_tiger` — 7,300 rows
`LINEARID`, `FULLNAME`, `RTTYP`, `MTFCC`, `length_miles` (per-segment length in EPSG:2815). No geometry column (segments live in `stl_roads_shp/`).

### `stl_acs_demographics` — 104 rows
Columns listed in the ACS table above, plus `state`/`county`/`tract` FIPS and `GEOID` (join key to `stl_census_tracts_geo.GEOID` and `potholes.tract_geoid`).

---

## Methodology — `stl_reporting_rates_map.html`

Interactive folium/Leaflet map with eight toggleable tract choropleths, per-layer
HTML legends, and hover tooltips. Pipeline in `map_reporting_rates.py`:

1. **Tract polygons** — `stl_tracts_shp` filtered to `COUNTYFP = '510'`.
2. **Road miles per tract** — roads and tracts reprojected to **EPSG:2815**
   (NAD83(HARN) Missouri East, feet), then `geopandas.overlay(...,
   how="intersection")` clips each road line to the tract polygons it crosses;
   clipped lengths are summed per tract and divided by 5,280. Mileage is also
   split by TIGER `MTFCC` class: **major** = S1100/S1200 + S1630/S1640 ramps &
   service roads (~75 mi), **residential** = S1400/S1500 local streets
   (~499 mi), **alley** = S1730 (~6 mi — severe TIGER undercoverage), rest =
   other.
3. **Report counts** — per tract, total and by `DESCRIPTION` class
   (`Residnl` / `Major St` / `Alley`).
4. **Metrics**
   - `reports_per_road_mile` = `total_reports / road_miles` — street-network
     exposure-normalized reporting rate.
   - `reports_per_1k_residents` = `total_reports / total_pop × 1,000`.
   - `pct_below_poverty` = `below_poverty / poverty_universe × 100`.
   - `pct_zero_vehicle_hh` = `zero_vehicle_hh / hh_vehicles_universe × 100`.
   - `pct_no_internet_hh` = `no_internet_hh / hh_internet_universe × 100`.
   - **`underreporting_risk` = `1 − rank(pct=True)` of
     `reports_per_road_mile`** — a 0–1 percentile-flipped score where ~1.0 marks
     tracts producing the fewest 311 reports *relative to their street mileage*.
     It is a screening heuristic, not a measurement: low values can also reflect
     genuinely better road surfaces.
   - `resid_rpts_per_resid_mile` = `resid_reports / resid_road_miles` —
     residential rate with street-composition confound removed (CSB `Residnl`
     reports vs S1400-class mileage).
   - `resid_to_major_rate_ratio` = `resid_rpts_per_resid_mile /
     major_rpts_per_major_mile` — <1 means major streets attract reports much
     faster than residential blocks. **Masked where `major_road_miles` < 1**
     (only ~24 tracts qualify; TIGER codes most arterials as S1400, so the
     major denominator is tiny for most tracts).
   - `resid_underreporting_risk` = `1 − rank(pct=True)` of
     `resid_rpts_per_resid_mile` — residential-only underreporting percentile.
   - `pct_public` = `public_reports / (public_reports + staff_reports) × 100` —
     share of channel-identified reports filed by residents. Staff channels =
     `NSO`, `INTERNAL`, `DEPT_REF`; unattributable `CALLERTYPE`s (`NULL`,
     `INDETERMINATE`, `OTHER`) are excluded from the denominator. Low values
     flag tracts where reporting is driven by city canvassing rather than
     resident 311 engagement.
5. **Rendering** — each metric is a `folium.FeatureGroup` choropleth (branca
   linear colormaps, NULL → grey). Choropleths are **mutually exclusive** via a
   custom Leaflet control with real radio inputs (metrics are excluded from the
   stock layer control with `control=False`, so only Esri basemap radios appear
   there); the radio `change` handler `addLayer`s the selection, `removeLayer`s
   the rest, and swaps the matching HTML legend div.

### Linking reports to tracts (`link_potholes_to_tracts.py`)
`SRX`/`SRY` are treated as EPSG:3857, positive-`SRX` sign errors flipped
(5 rows — St. Louis is always western-hemisphere mercator), reprojected to
EPSG:4269, then spatial-joined `predicate="within"` against tract polygons and
written to `potholes.tract_geoid` keyed on `rowid` (because `REQUESTID` has
duplicates). Match rate: **74,211 / 74,269 (99.9%)**.

### `repair_days` (`import_potholes.py`)
`(DATETIMECLOSED − DATETIMEINIT).total_seconds() / 86400`, computed once at
import so SQL queries can aggregate it directly.

---

## Usage — rebuilding from scratch

`pipeline.sh` runs the full pipeline in dependency order:

```bash
./pipeline.sh
```

Steps: `main.py` → `import_potholes.py` → `import_neighborhood_census_data.py`
→ `link_potholes_to_tracts.py` → `map_reporting_rates.py` →
`generate_reports.py`.

- Aborts on first failure (`set -euo pipefail`), works from any cwd.
- **Prerequisites:** the project venv at `.venv/` (`uv sync`) and a Census API
  key — either `export CENSUS_API_KEY=<key>` or rely on the fallback inlined in
  `import_neighborhood_census_data.py`.
- The `neighborhoods` table is **not** rebuilt by the pipeline — it was
  populated manually.
- Scripts can also be run individually (`./.venv/bin/python <script>.py`) if
  only one step changed — mind the ordering caveats below.

## Python files

| File | Role |
|---|---|
| `main.py` | Downloads `csb.zip`, streams each yearly CSV, keeps pothole-code rows, writes `potholes.csv` (+ `source_file` column). |
| `import_potholes.py` | Loads `potholes.csv`, parses 4 date columns, adds `repair_days`, writes the `potholes` table (`if_exists="replace"`) + 3 indexes. **Re-running drops `tract_geoid` — re-run `link_potholes_to_tracts.py` afterward.** |
| `import_neighborhood_census_data.py` | Downloads tract + road TIGER zips, computes per-segment `length_miles`, pulls ACS variables via the Census API (`CENSUS_API_KEY` env var, with a key currently inlined as fallback), writes `stl_census_tracts_geo`, `stl_roads_tiger`, `stl_acs_demographics`. |
| `link_potholes_to_tracts.py` | Point-in-polygon backfill of `potholes.tract_geoid` + `idx_tract_geoid` (see methodology). |
| `map_reporting_rates.py` | Builds `stl_reporting_rates_map.html` and prints the lowest/highest reporting-rate tracts to the console. |
| `generate_reports.py` | Computes statistical conclusions (correlations, income-quartile rates, outreach-priority ranking, estimated reporting gaps, Delmar Divide + yearly breakdowns) and writes `analysis_report.md`. |
| `pipeline.sh` | Runs the six scripts above in order (`main.py` → `import_potholes.py` → `import_neighborhood_census_data.py` → `link_potholes_to_tracts.py` → `map_reporting_rates.py` → `generate_reports.py`) to rebuild the DB, map, and report from scratch. |

## Known data quirks

- `REQUESTID` is not unique (duplicates exist) — use `rowid` for row-level ops.
- `PRJCOMPLETEDATE` `1900-01-01` = sentinel for "not completed".
- `repair_days` can be negative (close-before-open data noise) — the earlier
  neighborhood query guarded with `repair_days >= 0`.
- `NEIGHBORHOOD` is REAL, not INTEGER — cast before joining `neighborhoods`.
- Reports measure **reporting behavior**, which is a function of both road
  condition and residents' propensity to call/file 311 — the motivation for the
  underreporting layers.
- ACS uses `-666666666` as a sentinel for suppressed estimates (3 tracts lack
  `median_hh_income`); all scripts mask negative ACS values to NULL on load.
- `DESCRIPTION`/`PROBLEMCODE` classify reports as `Potholes - Residnl` /
  `Major St` / `Alley` (2 rows use a `Resid'l` spelling variant); TIGER `MTFCC`
  classes don't map perfectly — most arterials are S1400, and alley mileage is
  severely undercovered.
