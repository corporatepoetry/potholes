"""verify_pipeline.py — standalone integrity audit for the potholes pipeline.

Runs assertion-style checks against the processed artifacts (stl_potholes.db,
stl_tracts_shp/, stl_roads_shp/) after `pipeline.sh` completes. Every check
prints PASS/FAIL with diagnostics; the script exits non-zero if any check in
the CRITICAL tier fails, so it can be wired into CI or a pre-publish gate.

Usage:
    .venv/bin/python verify_pipeline.py            # run everything
    .venv/bin/python verify_pipeline.py --db other.db --tracts x.shp --roads y.shp
"""

import argparse
import sqlite3
import sys

import geopandas as gpd
import numpy as np
import pandas as pd

# ----------------------------------------------------------------------------
# Tolerances — relax these if a check is advisory rather than a hard failure.
# ----------------------------------------------------------------------------
STL_COUNTY_FIPS = "29510"          # St. Louis City county-equivalent
STREET_EPSG = 2815               # NAD83(HARN) Missouri East, US survey feet
EXPECTED_TRACT_YEAR = "2023"     # TIGER vintage the pipeline was built against

# Web-Mercator envelope covering St. Louis City with generous padding.
# lon -90.45..-90.05, lat 38.45..38.90 -> EPSG:3857 meters.
MERC_X_MIN, MERC_X_MAX = -10061295, -10016807
MERC_Y_MIN, MERC_Y_MAX = 4647896, 4732359

# Analytic tolerances (fractions of the potholes table).
MAX_DUP_FRACTION = 0.001         # duplicate REQUESTIDs allowed
MAX_UNMATCHED_FRACTION = 0.02    # coord-having rows allowed to fall outside tracts
MIN_MAJOR_MILES_FOR_RATIO = 1.0  # mirrors the mask in the analysis scripts

_failures = {"critical": [], "moderate": [], "minor": []}


def check(condition, message, severity="critical", detail=""):
    """Assert-style check: records PASS/FAIL instead of stopping at first failure."""
    status = "PASS" if condition else "FAIL"
    line = f"[{status}] ({severity:8s}) {message}"
    if detail and not condition:
        line += f"  -> {detail}"
    print(line)
    if not condition:
        _failures[severity].append(message)
    return condition


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default="stl_potholes.db")
    ap.add_argument("--tracts", default="stl_tracts_shp/tl_2023_29_tract.shp")
    ap.add_argument("--roads", default="stl_roads_shp/tl_2023_29510_roads.shp")
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)

    # =========================================================================
    print("\n=== 1. Schema & table presence ===")
    # =========================================================================
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("potholes", "stl_acs_demographics", "stl_roads_tiger",
              "stl_census_tracts_geo"):
        check(t in tables, f"table '{t}' exists", "critical")
    pcols = {r[1] for r in conn.execute("PRAGMA table_info(potholes)")}
    check("tract_geoid" in pcols,
          "potholes.tract_geoid column exists (link step ran)", "critical")

    # =========================================================================
    print("\n=== 2. CRS & spatial-join integrity ===")
    # =========================================================================
    tracts = gpd.read_file(args.tracts)
    stl_tracts = tracts.loc[tracts["COUNTYFP"] == "510",
                            ["GEOID", "NAME", "geometry"]].copy()
    check(len(stl_tracts) > 0, "St. Louis City tracts (COUNTYFP=510) found",
          "critical", f"got {len(stl_tracts)}")
    check(stl_tracts["GEOID"].is_unique, "tract GEOIDs are unique", "critical")
    check(stl_tracts["GEOID"].str.startswith(STL_COUNTY_FIPS).all(),
          "every tract GEOID starts with 29510", "critical")

    roads = gpd.read_file(args.roads)

    # The point-in-polygon join itself is performed in a geographic CRS in
    # link_potholes_to_tracts.py; lengths must be measured in a projected CRS.
    roads_ft = roads.to_crs(STREET_EPSG)
    unit_len = roads_ft.geometry.length.median()
    check(50 < unit_len < 50000,
          "EPSG:2815 reprojection yields plausible segment lengths (feet)",
          "critical", f"median segment length = {unit_len:.0f}")

    # Ticket conservation across the spatial join: every row that entered the
    # sjoin (SRX & SRY non-null) must end up either matched or explicitly
    # unmatched — never silently dropped or double-counted.
    n_total = conn.execute("SELECT COUNT(*) FROM potholes").fetchone()[0]
    n_with_coords = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE SRX IS NOT NULL AND SRY IS NOT NULL"
    ).fetchone()[0]
    n_matched = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE tract_geoid IS NOT NULL"
    ).fetchone()[0]
    n_null_coords = n_total - n_with_coords
    n_unmatched = n_with_coords - n_matched
    print(f"     total={n_total:,} with_coords={n_with_coords:,} "
          f"matched={n_matched:,} unmatched={n_unmatched:,} "
          f"null_coords={n_null_coords:,}")
    check(n_matched <= n_with_coords,
          "matched count cannot exceed rows that entered the join", "critical")
    check(n_unmatched / max(n_with_coords, 1) <= MAX_UNMATCHED_FRACTION,
          f"unmatched fraction <= {MAX_UNMATCHED_FRACTION:.0%}",
          "moderate", f"{n_unmatched} rows fell outside tracts "
                      "(includes boundary 'within' drops and junk coords)")

    # Every written tract_geoid must be a real St. Louis tract GEOID.
    orphan = conn.execute(
        """SELECT COUNT(*) FROM potholes p
           WHERE p.tract_geoid IS NOT NULL AND p.tract_geoid NOT IN
                 (SELECT GEOID FROM stl_census_tracts_geo)""").fetchone()[0]
    check(orphan == 0, "no tract_geoid orphans vs stl_census_tracts_geo",
          "critical", f"{orphan} orphan GEOIDs")

    # Coordinate plausibility: SRX/SRY must sit inside the STL Web-Mercator
    # envelope *before* the sign fix. Positive SRX or near-zero SRY is junk.
    abs_x_min, abs_x_max = sorted((abs(MERC_X_MIN), abs(MERC_X_MAX)))
    bad_coords = conn.execute(
        f"""SELECT COUNT(*) FROM potholes
            WHERE SRX IS NOT NULL AND SRY IS NOT NULL
              AND (ABS(SRX) NOT BETWEEN {abs_x_min} AND {abs_x_max}
                   OR SRY NOT BETWEEN {MERC_Y_MIN} AND {MERC_Y_MAX}
                   OR SRX >= 0)"""
    ).fetchone()[0]
    check(bad_coords == 0,
          "all SRX/SRY fall inside the St. Louis EPSG:3857 envelope",
          "moderate", f"{bad_coords} rows have implausible coordinates "
                      "(the SRX sign-flip in link_potholes_to_tracts.py does "
                      "not catch bad SRY)")

    # Reproduction of the boundary-drop audit: 'within' drops points exactly on
    # a shared edge; list them rather than letting them vanish silently.
    df = pd.read_sql(
        "SELECT rowid, SRX, SRY, tract_geoid FROM potholes "
        "WHERE SRX IS NOT NULL AND SRY IS NOT NULL", conn)
    df["SRX"] = df["SRX"].where(df["SRX"] < 0, -df["SRX"])
    pts = gpd.GeoDataFrame(
        df, geometry=gpd.points_from_xy(df["SRX"], df["SRY"]),
        crs="EPSG:3857").to_crs(4269)
    tj = gpd.sjoin(pts, stl_tracts[["GEOID", "geometry"]],
                   predicate="within", how="left")
    tj = tj[~tj.index.duplicated(keep="first")]
    rematched = tj["GEOID"].notna().sum()
    check(rematched == n_matched,
          "independent re-run of the sjoin reproduces stored match count",
          "moderate", f"re-join matched {rematched:,} vs stored {n_matched:,}")
    boundary_drops = tj[tj["GEOID"].isna() & pts.geometry.within(
        stl_tracts.union_all().buffer(1e-5))]
    if len(boundary_drops):
        print(f"     {len(boundary_drops)} points sit within ~1m of the city "
              "boundary or a tract edge -> dropped by predicate='within'")

    # =========================================================================
    print("\n=== 3. Filtering & deduplication ===")
    # =========================================================================
    dup_ids = conn.execute(
        "SELECT COUNT(*) FROM (SELECT REQUESTID FROM potholes "
        "GROUP BY REQUESTID HAVING COUNT(*) > 1)").fetchone()[0]
    dup_rows = conn.execute(
        "SELECT SUM(c - 1) FROM (SELECT COUNT(*) c FROM potholes "
        "GROUP BY REQUESTID HAVING c > 1)").fetchone()[0] or 0
    check(dup_rows / n_total <= MAX_DUP_FRACTION,
          f"duplicate rows <= {MAX_DUP_FRACTION:.1%} of table",
          "critical", f"{dup_rows:,} surplus rows across {dup_ids:,} "
                      "REQUESTIDs — dedupe before computing rates")

    n_cancelled = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE DATECANCELLED IS NOT NULL"
    ).fetchone()[0]
    n_open = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE DATETIMECLOSED IS NULL "
        "AND DATECANCELLED IS NULL").fetchone()[0]
    # Cancelled rows stay in the table (overview/region queries need them for
    # pct_cancelled), but per-tract rate queries must filter them out. Assert
    # the filter exists in both analysis scripts.
    for script in ("map_reporting_rates.py", "generate_reports.py"):
        src = open(script, encoding="utf-8").read()
        check("DATECANCELLED IS NULL" in src,
              f"{script} filters cancelled requests from rate denominators",
              "critical", f"{n_cancelled:,} cancelled rows are in the table "
                          f"but {script} has no DATECANCELLED IS NULL filter")
    print(f"     (info) {n_open:,} rows neither closed nor cancelled")

    # Non-pothole categories that slipped through the substring filter.
    non_pothole = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE PROBLEMCODE NOT LIKE '%othole%'"
    ).fetchone()[0]
    check(non_pothole == 0, "no non-pothole PROBLEMCODEs in the table",
          "moderate", f"{non_pothole} rows")
    desc_counts = pd.read_sql(
        "SELECT DESCRIPTION, COUNT(*) n FROM potholes GROUP BY 1", conn)
    allowed = {"Potholes - Residnl", "Potholes - Resid'l",
               "Potholes - Major St", "Potholes - Alley"}
    unexpected = set(desc_counts["DESCRIPTION"]) - allowed
    check(not unexpected, "DESCRIPTION values are all in the pothole whitelist",
          "moderate", f"unexpected: {unexpected}")

    # Demand-vs-need: staff channels must be separable from resident reports.
    staff = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE CALLERTYPE IN "
        "('NSO','INTERNAL','DEPT_REF')").fetchone()[0]
    print(f"     (info) staff-initiated reports: {staff:,} "
          f"({100 * staff / n_total:.1f}%) — verify headline rates use the "
          "resident-only subset if measuring articulated demand")
    staffish_public = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE CALLERTYPE IN "
        "('ALD LTR','CSB LTR','CSB VCML','SEECLKFX','COB OFFICE',"
        "'FIRE STATION','SLRP','ADMIN BUILDING')").fetchone()[0]
    check(staffish_public == 0,
          "no city-staff-like CALLERTYPEs counted as 'public'",
          "moderate", f"{staffish_public} rows (ALD LTR, CSB LTR, ...) fall "
                      "outside the staff list used in the analysis SQL")

    # =========================================================================
    print("\n=== 4. Denominators, NaN propagation & sentinel values ===")
    # =========================================================================
    acs = pd.read_sql("SELECT * FROM stl_acs_demographics", conn)
    for c in acs.select_dtypes("number").columns:
        n_neg = (acs[c] < 0).sum()
        check(n_neg == 0, f"ACS column '{c}' has no negative sentinels",
              "moderate", f"{n_neg} rows still hold e.g. -666666666 — "
                          "masked in pandas downstream but raw in the DB")
    check((acs["total_pop"].fillna(0) > 0).all(),
          "no zero/NULL total_pop tracts (per-1k denominator)", "moderate",
          f"{(acs['total_pop'].fillna(0) <= 0).sum()} tracts")
    for den in ("poverty_universe", "hh_vehicles_universe",
                "hh_internet_universe"):
        check((acs[den].fillna(0) > 0).all(),
              f"no zero/NULL {den} (pct denominator)", "moderate",
              f"{(acs[den].fillna(0) <= 0).sum()} tracts")

    # Per-tract road miles, recomputed the same way the analysis scripts do.
    pieces = gpd.overlay(
        roads_ft[["geometry", "MTFCC"]],
        stl_tracts.to_crs(STREET_EPSG)[["GEOID", "geometry"]],
        how="intersection", keep_geom_type=False)
    pieces = pieces[pieces.geom_type.isin(["LineString", "MultiLineString"])]
    pieces["len_mi"] = pieces.geometry.length / 5280
    road_mi = pieces.groupby("GEOID")["len_mi"].sum()
    tracts_w = stl_tracts.merge(road_mi.rename("road_miles"),
                                left_on="GEOID", right_index=True, how="left")
    tracts_w["road_miles"] = tracts_w["road_miles"].fillna(0)
    check((tracts_w["road_miles"] > 0).all(),
          "every tract has nonzero road mileage", "moderate",
          f"{(tracts_w['road_miles'] <= 0).sum()} zero-mile tracts")

    ROAD_CLASS = {"S1100": "major", "S1200": "major", "S1630": "major",
                  "S1640": "major", "S1400": "resid", "S1500": "resid",
                  "S1730": "alley"}
    pieces["rc"] = pieces["MTFCC"].map(ROAD_CLASS).fillna("other")
    class_mi = pieces.pivot_table(index="GEOID", columns="rc",
                                  values="len_mi", aggfunc="sum")
    rep = pd.read_sql(
        "SELECT tract_geoid AS GEOID, COUNT(*) n, "
        "SUM(DESCRIPTION LIKE '%Major%') maj, "
        "SUM(DESCRIPTION LIKE '%Resid%') res "
        "FROM potholes WHERE tract_geoid IS NOT NULL GROUP BY 1", conn)
    m = (tracts_w.merge(rep, on="GEOID", how="left")
                 .merge(class_mi, left_on="GEOID", right_index=True, how="left")
                 .fillna(0))
    rr = m["res"] / m["resid"].replace(0, np.nan)
    mr = m["maj"] / m["major"].replace(0, np.nan)
    ratio = rr / mr
    check(not np.isinf(ratio[m["major"] >= MIN_MAJOR_MILES_FOR_RATIO]).any(),
          "no +inf resid/major rate ratios among unmasked tracts",
          "moderate", "division by a zero count survives errors='coerce' — "
                      "add an np.isinf guard")
    check(not np.isinf(m["n"] / m["road_miles"].replace(0, np.nan)).any(),
          "reports_per_road_mile is finite everywhere", "critical")

    # Extreme outlier scan on the headline rate (tiny-denominator blowups).
    rate = m["n"] / m["road_miles"].replace(0, np.nan)
    hi = rate.quantile(0.99)
    check(rate.max() < 5 * rate.median(),
          "headline rate has no >5x-median outlier (tiny-denominator artifact)",
          "moderate", f"max={rate.max():.0f} median={rate.median():.0f} "
                      f"p99={hi:.0f}")

    # =========================================================================
    print("\n=== 5. Cross-table consistency ===")
    # =========================================================================
    n_tracts_db = conn.execute(
        "SELECT COUNT(*) FROM stl_census_tracts_geo").fetchone()[0]
    n_tracts_acs = conn.execute(
        "SELECT COUNT(*) FROM stl_acs_demographics").fetchone()[0]
    check(n_tracts_db == len(stl_tracts) == n_tracts_acs,
          "tract count agrees across shapefile, geo table, and ACS table",
          "critical",
          f"shp={len(stl_tracts)} geo={n_tracts_db} acs={n_tracts_acs}")
    missing_acs = set(stl_tracts["GEOID"]) - set(acs["GEOID"])
    check(not missing_acs, "every city tract has an ACS row", "critical",
          f"missing: {sorted(missing_acs)}")

    neg_repair = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE repair_days < 0").fetchone()[0]
    print(f"     (info) {neg_repair:,} rows have negative repair_days "
          "(excluded from means by the >=0 CASE guards — verify intentionally)")
    null_init = conn.execute(
        "SELECT COUNT(*) FROM potholes WHERE DATETIMEINIT IS NULL"
    ).fetchone()[0]
    check(null_init == 0, "DATETIMEINIT parsed for every row", "minor",
          f"{null_init} NULLs")

    # =========================================================================
    print("\n=== Summary ===")
    n_crit = len(_failures["critical"])
    n_mod = len(_failures["moderate"])
    n_min = len(_failures["minor"])
    print(f"critical failures: {n_crit} | moderate: {n_mod} | minor: {n_min}")
    if _failures["critical"]:
        print("\nCRITICAL issues to resolve:")
        for f_ in _failures["critical"]:
            print(f"  - {f_}")
    conn.close()
    sys.exit(1 if n_crit else 0)


if __name__ == "__main__":
    main()
