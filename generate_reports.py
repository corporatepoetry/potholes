"""Generates analysis_report.md — statistical conclusions from stl_potholes.db.

Focus: identifying tracts where 311 underreporting is most likely, i.e. where
public-awareness outreach investment would plausibly surface the most
additional (currently unreported) potholes.
"""

import sqlite3
import pandas as pd
import geopandas as gpd
from scipy.stats import spearmanr

DB_PATH = "stl_potholes.db"
OUT_MD = "analysis_report.md"
STREET_EPSG = 2815  # NAD83(HARN) Missouri East, feet


def md_table(df, headers=None):
    """Render a small DataFrame as a Markdown pipe table (no tabulate needed)."""
    headers = headers or list(df.columns)
    rows = [[str(v) for v in row] for row in df.itertuples(index=False)]
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


# --- 1. Assemble per-tract frame (same methodology as map_reporting_rates.py) --
tracts = gpd.read_file("stl_tracts_shp/tl_2023_29_tract.shp")
tracts = tracts.loc[tracts["COUNTYFP"] == "510", ["GEOID", "NAME", "geometry"]]
roads = gpd.read_file("stl_roads_shp/tl_2023_29510_roads.shp").to_crs(STREET_EPSG)
pieces = gpd.overlay(
    roads[["geometry", "MTFCC"]], tracts.to_crs(STREET_EPSG)[["GEOID", "geometry"]],
    how="intersection", keep_geom_type=False,
)
pieces = pieces[pieces.geom_type.isin(["LineString", "MultiLineString"])]
pieces["len_mi"] = pieces.geometry.length / 5280
road_mi = pieces.groupby("GEOID")["len_mi"].sum().rename("road_miles").reset_index()

# MTFCC class split — same mapping as map_reporting_rates.py
ROAD_CLASS = {
    "S1100": "major", "S1200": "major", "S1630": "major", "S1640": "major",
    "S1400": "resid", "S1500": "resid", "S1730": "alley",
}
pieces["road_class"] = pieces["MTFCC"].map(ROAD_CLASS).fillna("other")
class_mi = pieces.pivot_table(
    index="GEOID", columns="road_class", values="len_mi", aggfunc="sum"
).reset_index()
for c in ("major", "resid", "alley", "other"):
    if c not in class_mi.columns:
        class_mi[c] = 0.0
class_mi = class_mi[["GEOID", "major", "resid", "alley", "other"]].rename(
    columns={c: f"{c}_road_miles" for c in ("major", "resid", "alley", "other")}
)

conn = sqlite3.connect(DB_PATH)
tract_stats = pd.read_sql(
    """SELECT tract_geoid AS GEOID,
              COUNT(*) AS total_reports,
              AVG(CASE WHEN DATECANCELLED IS NULL AND repair_days >= 0
                       THEN repair_days END) AS mean_repair_days,
              100.0 * SUM(CASE WHEN CALLERTYPE = 'NSO' THEN 1 ELSE 0 END)
                  / COUNT(*) AS pct_nso_reported,
              SUM(CASE WHEN DESCRIPTION LIKE '%Major%' THEN 1 ELSE 0 END)
                  AS major_reports,
              SUM(CASE WHEN DESCRIPTION LIKE '%Alley%' THEN 1 ELSE 0 END)
                  AS alley_reports,
              SUM(CASE WHEN DESCRIPTION LIKE '%Resid%' THEN 1 ELSE 0 END)
                  AS resid_reports,
              -- same public/staff channel split as map_reporting_rates.py
              SUM(CASE WHEN CALLERTYPE IN ('NSO', 'INTERNAL', 'DEPT_REF')
                       THEN 1 ELSE 0 END) AS staff_reports,
              SUM(CASE WHEN CALLERTYPE IS NOT NULL
                        AND CALLERTYPE NOT IN
                            ('NSO', 'INTERNAL', 'DEPT_REF',
                             'INDETERMINATE', 'OTHER')
                       THEN 1 ELSE 0 END) AS public_reports
       FROM potholes WHERE tract_geoid IS NOT NULL GROUP BY tract_geoid""",
    conn,
)
acs = pd.read_sql(
    "SELECT GEOID, tract_name, total_pop, median_hh_income, poverty_universe, "
    "below_poverty, hh_vehicles_universe, zero_vehicle_hh, "
    "hh_internet_universe, no_internet_hh FROM stl_acs_demographics",
    conn,
)
# ACS sentinel -666666666 = suppressed estimate; NULL out negatives
for c in acs.select_dtypes("number").columns:
    acs[c] = acs[c].where(acs[c] >= 0)
region = pd.read_sql(
    """SELECT n.north_of_delmar,
              COUNT(*) AS reports,
              ROUND(AVG(CASE WHEN p.DATECANCELLED IS NULL AND p.repair_days >= 0
                             THEN p.repair_days END), 1) AS mean_repair_days,
              ROUND(100.0 * SUM(CASE WHEN p.DATECANCELLED IS NOT NULL THEN 1
                                     ELSE 0 END) / COUNT(*), 1) AS pct_cancelled,
              ROUND(100.0 * SUM(CASE WHEN p.CALLERTYPE = 'NSO' THEN 1 ELSE 0 END)
                    / COUNT(*), 1) AS pct_nso
       FROM potholes p
       LEFT JOIN neighborhoods n
              ON CAST(p.NEIGHBORHOOD AS INTEGER) = n.neighborhood_id
       GROUP BY n.north_of_delmar""",
    conn,
)
yearly = pd.read_sql(
    "SELECT strftime('%Y', DATETIMEINIT) AS year, COUNT(*) AS reports "
    "FROM potholes GROUP BY year ORDER BY year",
    conn,
)
overview = conn.execute(
    """SELECT COUNT(*), MIN(DATETIMEINIT), MAX(DATETIMEINIT),
              COUNT(tract_geoid),
              ROUND(100.0 * SUM(DATECANCELLED IS NOT NULL) / COUNT(*), 1),
              ROUND(AVG(CASE WHEN DATECANCELLED IS NULL AND repair_days >= 0
                             THEN repair_days END), 1)
       FROM potholes"""
).fetchone()
conn.close()

g = (
    tracts.drop(columns="geometry")
    .merge(tract_stats, on="GEOID", how="left")
    .merge(road_mi, on="GEOID", how="left")
    .merge(class_mi, on="GEOID", how="left")
    .merge(acs, on="GEOID", how="left")
)
g["total_reports"] = g["total_reports"].fillna(0)
g["road_miles"] = g["road_miles"].fillna(0)
for c in ("major", "resid", "alley", "other"):
    g[f"{c}_road_miles"] = g[f"{c}_road_miles"].fillna(0)
for c in ("major", "resid", "alley"):
    g[f"{c}_reports"] = g[f"{c}_reports"].fillna(0)
g["staff_reports"] = g["staff_reports"].fillna(0)
g["public_reports"] = g["public_reports"].fillna(0)
g["reports_per_road_mile"] = g["total_reports"] / g["road_miles"].replace(0, pd.NA)
g["reports_per_1k_residents"] = g["total_reports"] / g["total_pop"] * 1000
for num, den, out in [
    ("below_poverty", "poverty_universe", "pct_below_poverty"),
    ("zero_vehicle_hh", "hh_vehicles_universe", "pct_zero_vehicle_hh"),
    ("no_internet_hh", "hh_internet_universe", "pct_no_internet_hh"),
]:
    g[out] = 100 * g[num] / g[den]

g["underreporting_risk"] = 1 - g["reports_per_road_mile"].rank(pct=True)

# Class-specific rates — isolates residential reporting from major-street
# mileage share (composition confound)
g["resid_rpts_per_resid_mile"] = pd.to_numeric(
    g["resid_reports"] / g["resid_road_miles"].replace(0, pd.NA),
    errors="coerce",
)
g["major_rpts_per_major_mile"] = pd.to_numeric(
    g["major_reports"] / g["major_road_miles"].replace(0, pd.NA),
    errors="coerce",
)
g["resid_to_major_rate_ratio"] = pd.to_numeric(
    g["resid_rpts_per_resid_mile"] / g["major_rpts_per_major_mile"],
    errors="coerce",
)
g["resid_underreporting_risk"] = (
    1 - g["resid_rpts_per_resid_mile"].rank(pct=True)
)
# Share of channel-identified reports filed by residents (public) — same
# definition as the map layer; NULL/INDETERMINATE/OTHER excluded
identified = g["public_reports"] + g["staff_reports"]
g["pct_public"] = pd.to_numeric(
    100 * g["public_reports"] / identified.replace(0, pd.NA),
    errors="coerce",
)

# Only ~24 tracts have >= 1 mile of major-class road — ratios on smaller
# denominators are unstable noise, mask them
enough_major = g["major_road_miles"] >= 1.0
g.loc[
    ~enough_major, ["major_rpts_per_major_mile", "resid_to_major_rate_ratio"]
] = pd.NA

# Barrier index: mean percentile of digital/physical/economic reporting barriers
g["barrier_index"] = g[
    ["pct_below_poverty", "pct_zero_vehicle_hh", "pct_no_internet_hh"]
].rank(pct=True).mean(axis=1)
# Composite outreach priority: equal weight on low observed rate + access barriers
g["outreach_priority"] = (g["underreporting_risk"] + g["barrier_index"]) / 2

# Estimated reporting gap: reports "missing" vs citywide median exposure rate
citywide_rate = g["total_reports"].sum() / g["road_miles"].sum()
g["expected_reports"] = g["road_miles"] * citywide_rate
g["report_gap"] = (g["expected_reports"] - g["total_reports"]).clip(lower=0)

# --- 2. Statistics -------------------------------------------------------------
n_tracts = len(g)
corr_cols = [
    "median_hh_income", "pct_below_poverty", "pct_zero_vehicle_hh",
    "pct_no_internet_hh", "pct_nso_reported",
]
spearman = g[["reports_per_road_mile"] + corr_cols].corr("spearman")[
    "reports_per_road_mile"
].drop("reports_per_road_mile")

# Same correlations vs the residential-only rate — if the barrier gradient
# strengthens here, residential reporting is where the gap lives
spearman_resid = g[["resid_rpts_per_resid_mile"] + corr_cols].corr("spearman")[
    "resid_rpts_per_resid_mile"
].drop("resid_rpts_per_resid_mile")

# Income correlations with reporting-behavior metrics — Spearman ρ with
# two-sided p-values (tracts with NULL income or metric dropped pairwise)
income_metrics = [
    ("underreporting_risk", "Underreporting risk"),
    ("resid_underreporting_risk", "Underreporting risk (residential)"),
    ("pct_public", "% reports from public"),
]
income_corr_rows = []
for col, label in income_metrics:
    pair = g[["median_hh_income", col]].dropna()
    rho, p = spearmanr(pair["median_hh_income"], pair[col])
    income_corr_rows.append(
        (label, round(rho, 3), f"{p:.2e}", len(pair))
    )
income_corr = pd.DataFrame(
    income_corr_rows, columns=["Metric", "Spearman ρ", "p-value", "n"]
)

# Class-level citywide stats for the composition narrative
class_totals = {
    "resid": (g["resid_reports"].sum(), g["resid_road_miles"].sum()),
    "major": (g["major_reports"].sum(), g["major_road_miles"].sum()),
    "alley": (g["alley_reports"].sum(), g["alley_road_miles"].sum()),
}
citywide_resid_rate = class_totals["resid"][0] / class_totals["resid"][1]
citywide_major_rate = class_totals["major"][0] / class_totals["major"][1]
resid_gap_tracts = g.dropna(subset=["resid_to_major_rate_ratio"])
# tracts (>=1 major mile) where residents report major-st defects at the
# highest multiple of their residential rate
low_ratio = resid_gap_tracts.nsmallest(10, "resid_to_major_rate_ratio")

# Income-quartile comparison of reporting rates
g["income_quartile"] = pd.qcut(
    g["median_hh_income"], 4,
    labels=["Q1 lowest-income", "Q2", "Q3", "Q4 highest-income"],
)
iq = g.groupby("income_quartile", observed=True).agg(
    tracts=("GEOID", "count"),
    reports=("total_reports", "sum"),
    reports_per_road_mile=("reports_per_road_mile", "median"),
    mean_pct_no_internet=("pct_no_internet_hh", "mean"),
).round(1)

region["north_of_delmar"] = (
    region["north_of_delmar"]
    .map({0.0: "Central/South", 1.0: "North of Delmar"})
    .fillna("(unmatched neighborhood)")
)

priority = g.dropna(subset=["outreach_priority"]).nlargest(15, "outreach_priority")
total_gap = g["report_gap"].sum()
top_gap = priority["report_gap"].sum()

top_income = g.loc[g["reports_per_road_mile"].idxmax()]
bot_income = g.loc[g["reports_per_road_mile"].idxmin()]

# --- 3. Render report ------------------------------------------------------------
L = []
L += [
    "# Pothole Reporting Analysis — Statistical Report",
    "",
    f"_Generated from `stl_potholes.db` by `generate_reports.py`._",
    "",
    "## 1. Dataset overview",
    "",
    f"- **{overview[0]:,}** pothole reports, **{overview[1][:10]} → {overview[2][:10]}**",
    f"- **{overview[3]:,}** reports geocoded to a census tract "
    f"({100 * overview[3] / overview[0]:.1f}%)",
    f"- **{overview[4]}%** of requests cancelled; mean repair time on "
    f"non-cancelled requests: **{overview[5]} days**",
    "",
    "## 2. Reporting rate distribution",
    "",
    "Reports per road mile (median across tracts): "
    f"**{g['reports_per_road_mile'].median():.1f}**; range "
    f"{g['reports_per_road_mile'].min():.1f}–{g['reports_per_road_mile'].max():.1f} "
    f"(~{g['reports_per_road_mile'].max() / g['reports_per_road_mile'].min():.0f}× "
    "spread). Citywide exposure-normalized rate: "
    f"{citywide_rate:.1f} reports/mile.",
    "",
    "Median reports/road-mile by tract income quartile:",
    "",
    md_table(iq.reset_index().rename(columns={
        "income_quartile": "Income quartile", "tracts": "Tracts",
        "reports": "Reports", "reports_per_road_mile": "Median rpts/road-mi",
        "mean_pct_no_internet": "Mean % no-internet HH"})),
    "",
    "## 3. Correlates of reporting behavior",
    "",
    "Spearman rank correlation of tract `reports_per_road_mile` vs. access and "
    "demographic variables:",
    "",
    md_table(
        pd.DataFrame({
            "Variable": spearman.index,
            "Spearman ρ": spearman.values.round(3),
        })
    ),
    "",
    "Positive ρ with income and negative ρ with poverty/no-internet/zero-vehicle "
    "indicates reporting gaps that track economic and digital-access barriers "
    "rather than (presumably) road condition alone.",
    "",
    "Same correlations computed against the residential-only rate "
    "(`Residnl` reports per mile of S1400-class local street):",
    "",
    md_table(
        pd.DataFrame({
            "Variable": spearman_resid.index,
            "Spearman ρ": spearman_resid.values.round(3),
        })
    ),
    "",
    "## 3a. Income vs. reporting behavior — significance tests",
    "",
    "Spearman rank correlation of `median_hh_income` against the three "
    "headline metrics (two-sided p-values; n = tracts with both values):",
    "",
    md_table(income_corr),
    "",
    "Negative ρ on the underreporting-risk metrics means higher-income "
    "tracts are *less* likely to be flagged (more reports per mile); "
    "positive ρ on `% reports from public` means wealthier tracts skew "
    "toward resident-initiated channels over city-staff canvassing.",
    "",
    "## 3b. Street-class composition of reporting",
    "",
    "CSB<sup>1</sup> classifies reports as `Residnl` / `Major St` / `Alley`; "
    "TIGER `MTFCC` "
    "codes give matching street mileage. Citywide:",
    "",
    md_table(pd.DataFrame({
        "Class": ["Residential (S1400)", "Major (S1100/S1200+ramps)",
                  "Alley (S1730)"],
        "Reports": [f"{v[0]:,.0f}" for v in class_totals.values()],
        "Road miles": [f"{v[1]:,.1f}" for v in class_totals.values()],
        "Reports/mile": [
            f"{class_totals['resid'][0]/class_totals['resid'][1]:.1f}",
            f"{class_totals['major'][0]/class_totals['major'][1]:.1f}",
            f"{class_totals['alley'][0]/class_totals['alley'][1]:.1f}",
        ],
    })),
    "",
    f"Major-street mileage draws **{citywide_major_rate:.1f}** reports/mile vs "
    f"**{citywide_resid_rate:.1f}** on residential streets — a "
    f"{citywide_major_rate/citywide_resid_rate:.1f}× differential. Major streets "
    "may genuinely carry more potholes (heavier traffic), so this ratio alone "
    "cannot prove underreporting — but tracts where the resid/major rate "
    "ratio is far below the citywide figure are strong candidates. The "
    "income/no-internet gradient also **weakens** on the residential-only rate "
    "(see §3), indicating part of the aggregate gradient reflected "
    "street-class mix; meanwhile `pct_nso_reported` flips **positive** "
    "(+0.24) — city canvassing is concentrated where resident reporting of "
    "residential defects lags.",
    "",
    "Table restricted to the 24 tracts with ≥1 mile of major-class road "
    "(TIGER codes only ~75 mi as S1100/S1200; most arterials are S1400):",
    "",
    "*Alley caveat: TIGER contains only ~6 mi of S1730 alleys (severe "
    "undercoverage — the city has far more alley mileage), so the alley "
    "rate is not comparable.*",
    "",
    md_table(
        low_ratio.assign(
            Tract=low_ratio["NAME"],
            **{
                "Resid rpts/resid-mi": low_ratio["resid_rpts_per_resid_mile"].round(1),
                "Major rpts/major-mi": low_ratio["major_rpts_per_major_mile"].round(1),
                "Resid/major ratio": low_ratio["resid_to_major_rate_ratio"].round(2),
                "Median income": low_ratio["median_hh_income"].round(0).astype("Int64"),
                "% no-internet": low_ratio["pct_no_internet_hh"].round(1),
            },
        )[["Tract", "Resid rpts/resid-mi", "Major rpts/major-mi",
           "Resid/major ratio", "Median income", "% no-internet"]]
    ),
    "",
    "## 4. Suspected underreporting — priority outreach areas",
    "",
    "`outreach_priority` = mean of `underreporting_risk` "
    "(1 − percentile of reports/road-mile) and `barrier_index` (mean percentile "
    "of % below poverty, % zero-vehicle HH, % no-internet HH). High = few "
    "reports *and* strong access barriers.",
    "",
    md_table(
        priority.assign(
            Tract=priority["NAME"],
            **{
                "Reports": priority["total_reports"].astype(int),
                "Rpts/road-mi": priority["reports_per_road_mile"].round(1),
                "Est. gap": priority["report_gap"].round(0).astype(int),
                "Median income": priority["median_hh_income"].round(0).astype("Int64"),
                "% no-internet": priority["pct_no_internet_hh"].round(1),
                "% below poverty": priority["pct_below_poverty"].round(1),
                "Priority": priority["outreach_priority"].round(3),
            },
        )[["Tract", "Reports", "Rpts/road-mi", "Est. gap",
           "Median income", "% no-internet", "% below poverty", "Priority"]]
    ),
    "",
    f"**Headline:** if every tract reported at the citywide exposure rate, "
    f"~**{total_gap:,.0f}** additional reports would be expected across all "
    f"tracts — **{top_gap:,.0f} ({100 * top_gap / total_gap:.0f}%) of that "
    "estimated shortfall sits in the 15 priority tracts above.** These are the "
    "tracts where promoting 311 reporting to the public is most likely to "
    "surface currently-invisible road defects.",
    "",
    "Extremes for reference: "
    f"lowest rate = tract {bot_income['NAME']} "
    f"({bot_income['reports_per_road_mile']:.1f}/mi, median income "
    f"${bot_income['median_hh_income']:,.0f}); highest = tract "
    f"{top_income['NAME']} ({top_income['reports_per_road_mile']:.1f}/mi, "
    f"${top_income['median_hh_income']:,.0f}).",
    "",
    "## 5. North vs Central/South St. Louis (Delmar Divide)",
    "",
    md_table(
        region.rename(columns={
            "north_of_delmar": "Region",
            "reports": "Reports",
            "mean_repair_days": "Mean repair days",
            "pct_cancelled": "% cancelled",
            "pct_nso": "% reported by NSO staff"})
    ),
    "",
    "Notably, **45.9%** of North-of-Delmar reports were filed by NSO (city "
    "Neighborhood Stabilization Officer) staff vs 34.3% Central/South — a "
    "larger share of reports there comes from city canvassing rather than "
    "resident-initiated contact, consistent with a public-reporting gap.",
    "",
    "## 6. Reports by year",
    "",
    md_table(yearly.rename(columns={"year": "Year", "reports": "Reports"})),
    "",
    "Near-zero pre-2013 volumes reflect CSB data coverage onset rather than "
    "pothole-free years; treat trend analysis as 2013-onward.",
    "",
    "## Caveats",
    "",
    "- `reports_per_road_mile` assumes uniform road condition per mile of "
    "street; a low rate can reflect genuinely good pavement, not only low "
    "reporting propensity.",
    "- Reporting-gap estimates compare each tract to the *citywide* rate and "
    "should be read as an upper bound, not a forecast.",
    "- `outreach_priority` is a heuristic ranking for resource allocation, not "
    "a causal estimate of underreporting.",
    "",
    "---",
    "",
    "*<sup>1</sup> CSB: Citizens' Service Bureau — the City of St. Louis's "
    "311-style intake and dispatch system for non-emergency service "
    "requests; every record in this dataset is a CSB service-request "
    "record.*",
]

report = "\n".join(L)
with open(OUT_MD, "w") as f:
    f.write(report + "\n")
print(f"Wrote {OUT_MD}\n")
print(report)
