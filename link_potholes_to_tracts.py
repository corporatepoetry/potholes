import sqlite3
import pandas as pd
import geopandas as gpd

DB_PATH = "stl_potholes.db"
conn = sqlite3.connect(DB_PATH)

# SRX/SRY are Web Mercator meters (EPSG:3857); TIGER tracts are NAD83 lat/lon (EPSG:4269)
df = pd.read_sql(
    "SELECT rowid, SRX, SRY FROM potholes WHERE SRX IS NOT NULL AND SRY IS NOT NULL", conn
)

# St. Louis is in the western hemisphere: a positive mercator X is a sign error
df["SRX"] = df["SRX"].where(df["SRX"] < 0, -df["SRX"])

points = gpd.GeoDataFrame(
    df, geometry=gpd.points_from_xy(df["SRX"], df["SRY"]), crs="EPSG:3857"
).to_crs("EPSG:4269")

tracts = gpd.read_file("stl_tracts_shp/tl_2023_29_tract.shp")
stl_tracts = tracts.loc[tracts["COUNTYFP"] == "510", ["GEOID", "geometry"]]

joined = gpd.sjoin(points, stl_tracts, predicate="within", how="left")
joined = joined[~joined.index.duplicated(keep="first")]  # rare boundary dupes

if "tract_geoid" not in [r[1] for r in conn.execute("PRAGMA table_info(potholes)")]:
    conn.execute("ALTER TABLE potholes ADD COLUMN tract_geoid TEXT")

# Write back keyed on rowid — REQUESTID is not unique in this dataset
conn.executemany(
    "UPDATE potholes SET tract_geoid = ? WHERE rowid = ?",
    [(g if pd.notna(g) else None, rid) for rid, g in zip(joined["rowid"], joined["GEOID"])],
)
conn.execute("CREATE INDEX IF NOT EXISTS idx_tract_geoid ON potholes(tract_geoid)")
conn.commit()

matched = joined["GEOID"].notna().sum()
print(
    f"Matched {matched:,} of {len(joined):,} reports to a census tract "
    f"({len(joined) - matched:,} outside city limits or with invalid coords)."
)
conn.close()
