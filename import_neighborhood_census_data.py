import io
import os
import zipfile
import sqlite3
import requests
import pandas as pd
import geopandas as gpd

DB_PATH = "stl_potholes.db"
conn = sqlite3.connect(DB_PATH)

# 1. Download U.S. Census TIGER/Line Tracts for St. Louis City (FIPS: State 29, County 510)
print("Downloading St. Louis City Census Tracts shapefile...")
tracts_url = "https://www2.census.gov/geo/tiger/TIGER2023/TRACT/tl_2023_29_tract.zip"
r = requests.get(tracts_url)
r.raise_for_status()
with zipfile.ZipFile(io.BytesIO(r.content)) as z:
    z.extractall("stl_tracts_shp")

tracts_gdf = gpd.read_file("stl_tracts_shp/tl_2023_29_tract.shp")
stl_tracts = tracts_gdf[tracts_gdf["COUNTYFP"] == "510"].copy()
stl_tracts.drop(columns="geometry").to_sql("stl_census_tracts_geo", conn, if_exists="replace", index=False)
print(f"Loaded {len(stl_tracts)} St. Louis City Census Tracts.")

# 2. Download U.S. Census TIGER/Line Roads for St. Louis City (FIPS 29510)
print("Downloading St. Louis City Roads shapefile...")
roads_url = "https://www2.census.gov/geo/tiger/TIGER2023/ROADS/tl_2023_29510_roads.zip"
r = requests.get(roads_url)
r.raise_for_status()
with zipfile.ZipFile(io.BytesIO(r.content)) as z:
    z.extractall("stl_roads_shp")

roads_gdf = gpd.read_file("stl_roads_shp/tl_2023_29510_roads.shp").to_crs("EPSG:2815")
roads_gdf["length_miles"] = roads_gdf.geometry.length / 5280.0
roads_gdf.drop(columns="geometry").to_sql("stl_roads_tiger", conn, if_exists="replace", index=False)
print(f"Loaded {len(roads_gdf)} road segments.")

# 3. Download ACS 5-Year Socioeconomic & Access Variables via Census API
# Requires a free Census API key: https://api.census.gov/data/key_signup.html
api_key = os.environ.get("CENSUS_API_KEY", "7fe2f6dc38327c7a943c7119e1ceb480e48e20b1")
if not api_key:
    raise SystemExit(
        "Census API requires a key. Get one free at "
        "https://api.census.gov/data/key_signup.html then: export CENSUS_API_KEY=<key>"
    )
print("Fetching ACS 5-Year demographic & socioeconomic data...")
acs_vars = {
    "NAME": "tract_name",
    "B01003_001E": "total_pop",
    "B19013_001E": "median_hh_income",
    "B17001_001E": "poverty_universe",
    "B17001_002E": "below_poverty",
    "B03002_001E": "race_universe",
    "B03002_003E": "non_hispanic_white",
    "B08201_001E": "hh_vehicles_universe",
    "B08201_002E": "zero_vehicle_hh",
    "B28002_001E": "hh_internet_universe",
    "B28002_013E": "no_internet_hh",
}

var_list = ",".join(acs_vars.keys())
acs_resp = requests.get(
    "https://api.census.gov/data/2022/acs/acs5",
    params={"get": var_list, "for": "tract:*", "in": "state:29 county:510", "key": api_key},
)
acs_resp.raise_for_status()
try:
    acs_raw = acs_resp.json()
except requests.exceptions.JSONDecodeError:
    raise SystemExit(f"Census API returned non-JSON response:\n{acs_resp.text[:500]}")

acs_df = pd.DataFrame(acs_raw[1:], columns=acs_raw[0]).rename(columns=acs_vars)
num_cols = list(acs_vars.values())[1:]
for col in num_cols:
    acs_df[col] = pd.to_numeric(acs_df[col], errors="coerce")
# ACS uses large negative sentinels (e.g. -666666666) for suppressed estimates —
# all pulled variables are counts/dollars, so negatives are safe to NULL out
acs_df[num_cols] = acs_df[num_cols].where(acs_df[num_cols] >= 0)

acs_df["GEOID"] = acs_df["state"] + acs_df["county"] + acs_df["tract"]
acs_df.to_sql("stl_acs_demographics", conn, if_exists="replace", index=False)
print(f"Loaded ACS socioeconomic metrics for {len(acs_df)} tracts.")

conn.close()
print("Done! All Census tract, road, and ACS tables saved to stl_potholes.db.")