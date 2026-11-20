import csv
import io
import sys
import zipfile

import requests

# The ArcGIS FeatureServer behind the "Pothole Reports" web map caps every
# response at 1500 rows and ignores resultOffset/orderByFields, making bulk
# export impractical. The City of St. Louis publishes the same Cityworks data
# as a weekly-updated bulk CSV export (one CSV per year, all CSB request types).
BULK_EXPORT_URL = "https://www.stlouis-mo.gov/data/upload/data-files/csb.zip"
OUTPUT_CSV = "potholes.csv"

# Pothole request types seen in the ArcGIS layer and in this export.
POTHOLE_CODES = {"Potholes - Residnl", "Potholes - Major St", "Potholes - Alley"}


def is_pothole_row(row):
    code = (row.get("PROBLEMCODE") or row.get("DESCRIPTION") or "").strip()
    return "pothole" in code.lower()


def main():
    print(f"Downloading {BULK_EXPORT_URL} ...", flush=True)
    response = requests.get(BULK_EXPORT_URL, timeout=300)
    response.raise_for_status()
    print(f"Downloaded {len(response.content) / 1e6:.1f} MB", flush=True)

    written = 0
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as out:
            writer = None
            for name in sorted(z.namelist()):
                if not name.lower().endswith(".csv"):
                    continue
                year_rows = 0
                with z.open(name) as member:
                    reader = csv.DictReader(
                        io.TextIOWrapper(member, encoding="utf-8-sig", errors="replace")
                    )
                    if writer is None:
                        fieldnames = list(reader.fieldnames or []) + ["source_file"]
                        writer = csv.DictWriter(out, fieldnames=fieldnames)
                        writer.writeheader()
                    for row in reader:
                        if is_pothole_row(row):
                            row["source_file"] = name
                            writer.writerow(row)
                            year_rows += 1
                print(f"{name}: {year_rows} pothole rows", flush=True)
                written += year_rows

    print(f"Saved {written} pothole rows to {OUTPUT_CSV}")
    if not written:
        sys.exit(1)


if __name__ == "__main__":
    main()
