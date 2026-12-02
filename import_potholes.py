import sqlite3
import pandas as pd

# Load CSV and parse dates
df = pd.read_csv("potholes.csv", low_memory=False)

# The CSB bulk export re-lists some tickets (same REQUESTID, same DATETIMEINIT,
# sometimes a differing CALLERTYPE). A request ID identifies one ticket event,
# so keep a single row per REQUESTID — otherwise per-tract counts are inflated.
dup_rows = int(df.duplicated(subset=["REQUESTID"]).sum())
df = df.drop_duplicates(subset=["REQUESTID"], keep="first")
if dup_rows:
    print(f"Dropped {dup_rows:,} duplicate REQUESTID rows "
          f"({len(df):,} remaining)")

for col in ["DATETIMEINIT", "DATETIMECLOSED", "DATECANCELLED", "PRJCOMPLETEDATE"]:
    df[col] = pd.to_datetime(df[col], errors="coerce")

# Pre-calculate repair duration in days for clean SQL querying
df["repair_days"] = (df["DATETIMECLOSED"] - df["DATETIMEINIT"]).dt.total_seconds() / 86400

# Write to a local SQLite database file
conn = sqlite3.connect("stl_potholes.db")
df.to_sql("potholes", conn, if_exists="replace", index=False)

# Add indexes on key grouping columns for instant queries
conn.execute("CREATE INDEX idx_neighborhood ON potholes(NEIGHBORHOOD);")
conn.execute("CREATE INDEX idx_problemcode ON potholes(PROBLEMCODE);")
conn.execute("CREATE INDEX idx_callertype ON potholes(CALLERTYPE);")
conn.close()
