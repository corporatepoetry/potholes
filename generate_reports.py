"""Generates analysis_report.md — statistical conclusions from stl_potholes.db.

Focus: identifying tracts where 311 underreporting is most likely, i.e. where
public-awareness outreach investment would plausibly surface the most
additional (currently unreported) potholes.
"""

import json
import os
import sqlite3
import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.stats import mannwhitneyu, pearsonr, spearmanr

DB_PATH = "stl_potholes.db"
OUT_MD = "analysis_report.md"
STATS_JSON = "src/data/findings_stats.json"
STREET_EPSG = 2815  # NAD83(HARN) Missouri East, feet


def md_table(df, headers=None):
    """Render a small DataFrame as a Markdown pipe table (no tabulate needed)."""
    headers = headers or list(df.columns)
    rows = [[str(v) for v in row] for row in df.itertuples(index=False)]
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


MAP_URL = "/maps/stl_reporting_rates_map.html"


def tract_link(name):
    """Inline-HTML deep link into the map's ?tract= selector. Same-tab
    navigation: Back returns to the report."""
    return f'<a href="{MAP_URL}?tract={name}">{name}</a>'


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
       FROM potholes
       -- cancelled requests are not articulated demand; keep them out of rates
       WHERE tract_geoid IS NOT NULL AND DATECANCELLED IS NULL
       GROUP BY tract_geoid""",
    conn,
)
acs = pd.read_sql(
    "SELECT GEOID, tract_name, total_pop, median_hh_income, poverty_universe, "
    "below_poverty, hh_vehicles_universe, zero_vehicle_hh, "
    "hh_internet_universe, no_internet_hh, race_universe, non_hispanic_white "
    "FROM stl_acs_demographics",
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
repair_days = pd.read_sql(
    "SELECT repair_days FROM potholes "
    "WHERE DATECANCELLED IS NULL AND repair_days >= 0",
    conn,
)["repair_days"]
channels = pd.read_sql(
    """SELECT tract_geoid AS GEOID, CALLERTYPE, COUNT(*) AS n
       FROM potholes
       WHERE tract_geoid IS NOT NULL AND DATECANCELLED IS NULL
         AND CALLERTYPE IS NOT NULL
         AND CALLERTYPE NOT IN ('NSO', 'INTERNAL', 'DEPT_REF',
                                'INDETERMINATE', 'OTHER')
       GROUP BY tract_geoid, CALLERTYPE""",
    conn,
)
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
# Resident-channel demand rate: staff-initiated canvassing (NSO/INTERNAL/
# DEPT_REF) is excluded so it can't mask low resident reporting — this is the
# articulated-demand rate the underreporting metric is meant to capture
g["public_reports_per_road_mile"] = pd.to_numeric(
    g["public_reports"] / g["road_miles"].replace(0, pd.NA),
    errors="coerce",
)
g["reports_per_1k_residents"] = g["total_reports"] / g["total_pop"] * 1000
for num, den, out in [
    ("below_poverty", "poverty_universe", "pct_below_poverty"),
    ("zero_vehicle_hh", "hh_vehicles_universe", "pct_zero_vehicle_hh"),
    ("no_internet_hh", "hh_internet_universe", "pct_no_internet_hh"),
]:
    g[out] = 100 * g[num] / g[den]
g["pct_nonwhite"] = 100 * (
    1 - g["non_hispanic_white"] / g["race_universe"].where(g["race_universe"] > 0)
)

g["underreporting_risk"] = 1 - g["public_reports_per_road_mile"].rank(pct=True)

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

# Estimated resident-demand gap: resident-channel reports "missing" vs the
# citywide resident-channel exposure rate (staff canvassing excluded so it
# can't mask low resident demand)
citywide_rate = g["total_reports"].sum() / g["road_miles"].sum()
citywide_public_rate = g["public_reports"].sum() / g["road_miles"].sum()
g["expected_reports"] = g["road_miles"] * citywide_public_rate
g["report_gap"] = (g["expected_reports"] - g["public_reports"]).clip(lower=0)

# --- 2. Statistics -------------------------------------------------------------
n_tracts = len(g)
corr_cols = [
    "median_hh_income", "pct_below_poverty", "pct_zero_vehicle_hh",
    "pct_no_internet_hh", "pct_nonwhite", "pct_nso_reported",
]


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    adj = np.empty_like(p)
    running = 0.0
    for k, i in enumerate(np.argsort(p)):
        running = max(running, (len(p) - k) * p[i])
        adj[i] = min(running, 1.0)
    return adj


def spearman_table(y):
    rows = []
    for c in corr_cols:
        pair = g[[y, c]].apply(pd.to_numeric, errors="coerce").dropna()
        rho, p = spearmanr(pair[y], pair[c])
        rows.append((c, rho, p, len(pair)))
    t = pd.DataFrame(rows, columns=["Variable", "rho", "p", "n"]).set_index("Variable")
    t["p_holm"] = holm(t["p"])
    return t


def render_spearman(t):
    return md_table(pd.DataFrame({
        "Variable": t.index,
        "Spearman ρ": t["rho"].round(3).values,
        "p-value": [f"{p:.2e}" for p in t["p"]],
        "Holm-adjusted p": [f"{p:.2e}" for p in t["p_holm"]],
        "n": t["n"].values,
    }))


def partial_spearman(y, x, z):
    d = g[[y, x, z]].apply(pd.to_numeric, errors="coerce").dropna().rank()

    def resid(a, b):
        return a - np.polyval(np.polyfit(b, a, 1), b)

    r, p = pearsonr(resid(d[y], d[z]), resid(d[x], d[z]))
    return r, p, len(d)


sp_all = spearman_table("reports_per_road_mile")
spearman = sp_all["rho"]
sig_all = [
    f"`{c}`" for c in corr_cols
    if c != "pct_nso_reported" and sp_all.loc[c, "p_holm"] < 0.05
]
sig_all_phrase = ", ".join(sig_all) if sig_all else "none of the tract measures"

# Same correlations vs the residential-only rate — if the barrier gradient
# strengthens here, residential reporting is where the gap lives
sp_resid = spearman_table("resid_rpts_per_resid_mile")
spearman_resid = sp_resid["rho"]
sp_public = spearman_table("public_reports_per_road_mile")

# Narrative claims about the residential-only gradient — computed from the
# tables above so the prose can't drift on a data refresh
_grad_vars = [c for c in corr_cols if c != "pct_nso_reported"]
gradient_verb = (
    "weakens"
    if spearman_resid[_grad_vars].abs().mean()
    < spearman[_grad_vars].abs().mean()
    else "strengthens"
)
nso_phrase = (
    f"moves from {spearman['pct_nso_reported']:+.2f} on the aggregate rate "
    f"to {spearman_resid['pct_nso_reported']:+.2f} residential-only"
)
nso_pub_rho = sp_public.loc["pct_nso_reported", "rho"]
nso_pub_p = sp_public.loc["pct_nso_reported", "p_holm"]
if nso_pub_p >= 0.05:
    nso_pub_claim = (
        "there is no clear link between canvassing share and resident reporting"
    )
elif nso_pub_rho < 0:
    nso_pub_claim = (
        "city canvassing is concentrated where resident reporting lags — "
        "consistent with Cook et al. (2024), who treat proactive city "
        "servicing as a proxy for need"
    )
else:
    nso_pub_claim = (
        "city canvassing is concentrated where resident reporting is strongest"
    )

partial_all = partial_spearman(
    "reports_per_road_mile", "pct_no_internet_hh", "median_hh_income"
)
partial_public = partial_spearman(
    "public_reports_per_road_mile", "pct_no_internet_hh", "median_hh_income"
)
_disadv = [
    "median_hh_income", "pct_below_poverty", "pct_zero_vehicle_hh",
    "pct_no_internet_hh", "pct_nonwhite",
]
_pc = g[_disadv].corr("spearman").abs().to_numpy()
_off = _pc[~np.eye(len(_disadv), dtype=bool)]
intercorr_lo, intercorr_hi = _off.min(), _off.max()

geo = tracts.to_crs(STREET_EPSG).reset_index(drop=True)
_nb = gpd.sjoin(geo[["geometry"]], geo[["geometry"]], predicate="intersects")
_nb = _nb[_nb.index != _nb["index_right"]]
W = np.zeros((len(geo), len(geo)))
W[_nb.index.to_numpy(), _nb["index_right"].to_numpy()] = 1.0
_rs = W.sum(axis=1, keepdims=True)
W = np.divide(W, _rs, out=np.zeros_like(W), where=_rs > 0)
_rng = np.random.default_rng(0)
N_PERM = 999


def morans_i(v):
    z = v - v.mean()
    return float(z @ W @ z / (z @ z))


_g_geo = g.set_index("GEOID").reindex(geo["GEOID"])
moran_rows = []
for col, label in [
    ("reports_per_road_mile", "Reports / road mile"),
    ("public_reports_per_road_mile", "Resident reports / road mile"),
    ("underreporting_risk", "Underreporting risk"),
]:
    v = pd.to_numeric(_g_geo[col], errors="coerce").astype(float)
    v = v.fillna(v.mean()).to_numpy()
    I = morans_i(v)
    sims = np.array([morans_i(_rng.permutation(v)) for _ in range(N_PERM)])
    moran_rows.append(
        (label, round(I, 3), round((1 + (sims >= I).sum()) / (N_PERM + 1), 3))
    )
moran = pd.DataFrame(moran_rows, columns=["Metric", "Moran's I", "Permutation p"])
moran_lo, moran_hi = moran["Moran's I"].min(), moran["Moran's I"].max()

_terc = pd.qcut(
    g["road_miles"], 3, labels=["Fewest road miles", "Middle", "Most road miles"]
)
rate_spread = (
    pd.to_numeric(g["reports_per_road_mile"], errors="coerce")
    .groupby(_terc, observed=True)
    .agg(["count", "median", "std"])
    .round(1)
)

# Income correlations with reporting-behavior metrics — Spearman ρ with
# two-sided p-values (tracts with NULL income or metric dropped pairwise)
income_metrics = [
    ("underreporting_risk", "Underreporting risk"),
    ("resid_underreporting_risk", "Underreporting risk (residential)"),
    ("pct_public", "% reports from public"),
]
income_corr_rows = []
income_p = {}
for col, label in income_metrics:
    pair = g[["median_hh_income", col]].dropna()
    rho, p = spearmanr(pair["median_hh_income"], pair[col])
    income_p[col] = p
    income_corr_rows.append(
        (label, round(rho, 3), f"{p:.2e}", len(pair))
    )
income_corr = pd.DataFrame(
    income_corr_rows, columns=["Metric", "Spearman ρ", "p-value", "n"]
)
resid_risk_note = (
    "" if income_p["resid_underreporting_risk"] < 0.05 else
    " The residential-only version is not statistically distinguishable "
    f"from zero (p = {income_p['resid_underreporting_risk']:.2f}), so the "
    "income link holds for the all-street metric only."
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
_ri = resid_gap_tracts[["resid_to_major_rate_ratio", "median_hh_income"]].apply(
    pd.to_numeric, errors="coerce"
).dropna()
ratio_income_rho, ratio_income_p = spearmanr(
    _ri["resid_to_major_rate_ratio"], _ri["median_hh_income"]
)
if ratio_income_p >= 0.05:
    ratio_tracks = "does not track"
elif ratio_income_rho > 0:
    ratio_tracks = "tracks"
else:
    ratio_tracks = "runs opposite to"
ratio_n_above_median = int(
    (low_ratio["median_hh_income"] > g["median_hh_income"].median()).sum()
)

# Income-quartile comparison of reporting rates
g["income_quartile"] = pd.qcut(
    g["median_hh_income"], 4,
    labels=["Q1 lowest-income", "Q2", "Q3", "Q4 highest-income"],
)
iq = g.groupby("income_quartile", observed=True).agg(
    tracts=("GEOID", "count"),
    reports=("total_reports", "sum"),
    reports_per_road_mile=("reports_per_road_mile", "median"),
    resident_rpts_per_road_mile=("public_reports_per_road_mile", "median"),
    mean_pct_no_internet=("pct_no_internet_hh", "mean"),
).round(1)
_q1 = g["income_quartile"] == "Q1 lowest-income"
_q4 = g["income_quartile"] == "Q4 highest-income"
q_test = {
    col: mannwhitneyu(
        pd.to_numeric(g.loc[_q1, col], errors="coerce").dropna(),
        pd.to_numeric(g.loc[_q4, col], errors="coerce").dropna(),
    ).pvalue
    for col in ("reports_per_road_mile", "public_reports_per_road_mile")
}

_ch = channels.merge(g[["GEOID", "income_quartile"]], on="GEOID").dropna(
    subset=["income_quartile"]
)
_ch["channel"] = _ch["CALLERTYPE"].where(_ch["CALLERTYPE"].isin(["PHONE", "WEB"]), "Other")
channel_mix = _ch.pivot_table(
    index="income_quartile", columns="channel", values="n", aggfunc="sum",
    observed=True,
).reindex(columns=["PHONE", "WEB", "Other"], fill_value=0)
channel_mix = (100 * channel_mix.div(channel_mix.sum(axis=1), axis=0)).round(1)
web_phrase = (
    "web is the largest resident channel in every quartile"
    if (channel_mix.idxmax(axis=1) == "WEB").all()
    else "the largest resident channel differs by quartile"
)

region["north_of_delmar"] = (
    region["north_of_delmar"]
    .map({0.0: "Central/South", 1.0: "North of Delmar"})
    .fillna("(unmatched neighborhood)")
)
nso_by_region = region.set_index("north_of_delmar")["pct_nso"]
nso_north = nso_by_region.get("North of Delmar", float("nan"))
nso_south = nso_by_region.get("Central/South", float("nan"))
nso_cmp = "a larger" if nso_north > nso_south else "a smaller"

priority = g.dropna(subset=["outreach_priority"]).nlargest(15, "outreach_priority")
total_gap = g["report_gap"].sum()
top_gap = priority["report_gap"].sum()

top_income = g.loc[g["reports_per_road_mile"].idxmax()]
bot_income = g.loc[g["reports_per_road_mile"].idxmin()]

yearly_n = yearly.set_index("year")["reports"]
coverage_start = yearly_n[yearly_n >= 0.1 * yearly_n.median()].index.min()
pre_coverage_reports = int(yearly_n[yearly_n.index < coverage_start].sum())
coverage_years = (
    pd.Timestamp(overview[2]) - pd.Timestamp(f"{coverage_start}-01-01")
).days / 365.25
barrier_top = g.nlargest(15, "barrier_index")
barrier_gap_share = 100 * barrier_top["report_gap"].sum() / total_gap

# --- 3. Render report ------------------------------------------------------------
L = []
L += [
    '# Pothole Reporting Analysis — Statistical Report&thinsp;'
    '<sup style="font-size: 0.6em"><a href="/reflection#report-verbiage">2</a></sup>',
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
    f"- **{int(g['total_reports'].sum()):,}** non-cancelled, tract-matched "
    "reports enter the per-tract rate calculations",
    f"- Median repair time **{repair_days.median():.1f} days** "
    f"({100 * (repair_days <= 7).mean():.0f}% within a week; 90th percentile "
    f"{repair_days.quantile(0.9):.0f} days)",
    f"- Full CSB coverage begins in **{coverage_start}**; earlier years hold "
    f"only {pre_coverage_reports} reports",
    "",
    "## 2. Reporting rate distribution",
    "",
    "Reports per road mile (median across tracts): "
    f"**{g['reports_per_road_mile'].median():.1f}**; range "
    f"{g['reports_per_road_mile'].min():.1f}–{g['reports_per_road_mile'].max():.1f} "
    f"(~{g['reports_per_road_mile'].max() / g['reports_per_road_mile'].min():.0f}× "
    "spread). Citywide exposure-normalized rate: "
    f"{citywide_rate:.1f} reports/mile (resident channels only: "
    f"{citywide_public_rate:.1f}).",
    "",
    "Median reports/road-mile by tract income quartile:",
    "",
    md_table(iq.reset_index().rename(columns={
        "income_quartile": "Income quartile", "tracts": "Tracts",
        "reports": "Reports", "reports_per_road_mile": "Median rpts/road-mi",
        "resident_rpts_per_road_mile": "Median resident rpts/road-mi",
        "mean_pct_no_internet": "Mean % no-internet HH"})),
    "",
    "Mann–Whitney test, lowest- vs highest-income quartile: "
    f"p = {q_test['reports_per_road_mile']:.1e} (all reports), "
    f"p = {q_test['public_reports_per_road_mile']:.1e} (resident reports only).",
    "",
    "Resident-channel mix by income quartile (% of resident-initiated reports):",
    "",
    md_table(channel_mix.reset_index().rename(columns={
        "income_quartile": "Income quartile", "PHONE": "% phone",
        "WEB": "% web", "Other": "% other"})),
    "",
    f"Phone accounts for {channel_mix.loc['Q1 lowest-income', 'PHONE']}% of "
    "resident reports in the lowest-income quartile vs "
    f"{channel_mix.loc['Q4 highest-income', 'PHONE']}% in the highest; "
    f"{web_phrase}.",
    "",
    "## 3. Correlates of reporting behavior",
    "",
    "Spearman rank correlation of tract `reports_per_road_mile` vs. access and "
    "demographic variables (Holm adjustment within each table):",
    "",
    render_spearman(sp_all),
    "",
    "After Holm correction, the all-channel rate is significantly associated "
    f"with {sig_all_phrase} (signs as shown). These are **tract-level "
    "associations**: they do not show that individual low-income or offline "
    "households report less (ecological fallacy), and they cannot rule out "
    "differences in road condition. The disadvantage measures are also highly "
    f"intercorrelated (|ρ| {intercorr_lo:.2f}–{intercorr_hi:.2f}), so the "
    "table cannot isolate which barrier matters: holding income constant, the "
    f"no-internet partial ρ is {partial_all[0]:+.3f} "
    f"(p = {partial_all[1]:.2e}, n = {partial_all[2]}).",
    "",
    "Same correlations computed against the residential-only rate "
    "(`Residnl` reports per mile of S1400-class local street):",
    "",
    render_spearman(sp_resid),
    "",
    "Same correlations against the resident-channel rate "
    "(`public_reports_per_road_mile`, the basis of `underreporting_risk`):",
    "",
    render_spearman(sp_public),
    "",
    "Holding income constant, the no-internet partial ρ on this rate is "
    f"{partial_public[0]:+.3f} (p = {partial_public[1]:.2e}). "
    f"`pct_nso_reported` has ρ = {nso_pub_rho:+.3f} "
    f"(Holm p = {nso_pub_p:.1e}): {nso_pub_claim}.",
    "",
    "## 3a. Income vs. reporting behavior — significance tests",
    "",
    "Spearman rank correlation of `median_hh_income` against the three "
    "headline metrics (two-sided p-values; n = tracts with both values):",
    "",
    md_table(income_corr),
    "",
    "Negative ρ on `underreporting_risk` means higher-income "
    "tracts are *less* likely to be flagged (more resident reports per mile); "
    "positive ρ on `% reports from public` means wealthier tracts skew "
    "toward resident-initiated channels over city-staff canvassing."
    f"{resid_risk_note}",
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
    "cannot prove underreporting. Tracts with a resid/major ratio far below "
    "the citywide figure are candidates for residential underreporting, but "
    f"this metric {ratio_tracks} the income gradient (ρ with median income = "
    f"{ratio_income_rho:+.2f}, p = {ratio_income_p:.2f}, n = {len(_ri)}); "
    f"{ratio_n_above_median} of the {len(low_ratio)} lowest-ratio tracts below "
    "have above-median income. The "
    f"income/no-internet gradient also **{gradient_verb}** on the "
    "residential-only rate "
    "(see §3), indicating part of the aggregate gradient reflected "
    f"street-class mix. `pct_nso_reported` {nso_phrase}, but that rise is "
    "partly mechanical — NSO reports are counted inside the residential "
    "numerator — so the resident-channel test in §3 is the valid one.",
    "",
    f"Table restricted to the {len(resid_gap_tracts)} tracts with ≥1 mile of "
    f"major-class road (TIGER codes only ~{class_totals['major'][1]:.0f} mi "
    "as S1100/S1200; most arterials are S1400):",
    "",
    f"*Alley caveat: TIGER contains only ~{class_totals['alley'][1]:.0f} mi of "
    "S1730 alleys (severe "
    "undercoverage — the city has far more alley mileage), so the alley "
    "rate is not comparable.*",
    "",
    md_table(
        low_ratio.assign(
            Tract=low_ratio["NAME"].map(tract_link),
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
    "## 3c. Spatial dependence & small denominators",
    "",
    "Moran's I (queen contiguity, row-standardized weights, "
    f"{N_PERM} permutations):",
    "",
    md_table(moran),
    "",
    f"Neighboring tracts have similar values (I = {moran_lo:.2f}–{moran_hi:.2f}). "
    f"Every p-value above treats the {n_tracts} tracts as independent, so the "
    "effective sample size is smaller and **those p-values are overstated**; "
    "read them as descriptive, not confirmatory.",
    "",
    "Spread of `reports_per_road_mile` by tract road-mile tercile:",
    "",
    md_table(rate_spread.reset_index().rename(columns={
        "road_miles": "Road-mile tercile", "count": "Tracts",
        "median": "Median rpts/road-mi", "std": "SD"})),
    "",
    "Rates in the tracts with the fewest road miles are noisier "
    f"(SD {rate_spread['std'].iloc[0]} vs {rate_spread['std'].iloc[-1]}), and "
    "percentile ranks weight every tract equally — treat individual "
    "small-tract rankings in §4 with caution.",
    "",
    "## 4. Suspected underreporting — priority outreach areas",
    "",
    "`outreach_priority` = mean of `underreporting_risk` "
    "(1 − percentile of *resident-channel* reports/road-mile — staff-initiated "
    "NSO/INTERNAL/DEPT_REF reports excluded so city canvassing can't mask low "
    "resident demand) and `barrier_index` (mean percentile "
    "of % below poverty, % zero-vehicle HH, % no-internet HH). High = few "
    "resident reports *and* strong access barriers.",
    "",
    md_table(
        priority.assign(
            Tract=priority["NAME"].map(tract_link),
            **{
                "Reports": priority["total_reports"].astype(int),
                "Resident rpts/mi": priority["public_reports_per_road_mile"].round(1),
                "Est. gap": priority["report_gap"].round(0).astype(int),
                "Median income": priority["median_hh_income"].round(0).astype("Int64"),
                "% no-internet": priority["pct_no_internet_hh"].round(1),
                "% below poverty": priority["pct_below_poverty"].round(1),
                "Priority": priority["outreach_priority"].round(3),
            },
        )[["Tract", "Reports", "Resident rpts/mi", "Est. gap",
           "Median income", "% no-internet", "% below poverty", "Priority"]]
    ),
    "",
    "**Headline:** if every tract's residents reported at the citywide "
    f"resident-channel exposure rate ({citywide_public_rate:.1f}/mile), "
    f"~**{total_gap:,.0f}** additional resident reports would be expected across all "
    f"tracts over ~{coverage_years:.0f} years of full CSB coverage "
    f"(~{total_gap / coverage_years:,.0f}/yr) — **{top_gap:,.0f} "
    f"({100 * top_gap / total_gap:.0f}%) of that "
    "estimated shortfall sits in the 15 priority tracts above.** That share is "
    "partly by construction, since priority is ranked partly on the same low "
    "resident rate that produces the gap; ranking on access barriers alone, "
    f"the top 15 tracts hold {barrier_gap_share:.0f}%. If pothole density per "
    "road mile is similar across tracts, these are the "
    "tracts where promoting 311 reporting to the public is most likely to "
    "surface currently-invisible road defects.",
    "",
    "Extremes for reference (all-channel rate): "
    f"lowest rate = tract {tract_link(bot_income['NAME'])} "
    f"({bot_income['reports_per_road_mile']:.1f}/mi, median income "
    f"${bot_income['median_hh_income']:,.0f}); highest = tract "
    f"{tract_link(top_income['NAME'])} "
    f"({top_income['reports_per_road_mile']:.1f}/mi, "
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
    f"Notably, **{nso_north}%** of North-of-Delmar reports were filed by NSO "
    f"(city Neighborhood Stabilization Officer) staff vs {nso_south}% "
    f"Central/South — {nso_cmp} share of reports there comes from city "
    "canvassing rather than resident-initiated contact. That is consistent "
    "with a public-reporting gap, but it may also reflect where NSO chooses "
    "to deploy staff; the data cannot separate the two.",
    "",
    "## 6. Reports by year",
    "",
    md_table(yearly.rename(columns={"year": "Year", "reports": "Reports"})),
    "",
    f"Near-zero pre-{coverage_start} volumes reflect CSB data coverage onset "
    "rather than pothole-free years; treat trend analysis as "
    f"{coverage_start}-onward.",
    "",
    "## Caveats",
    "",
    "- `reports_per_road_mile` assumes uniform road condition per mile of "
    "street; a low rate can reflect genuinely good pavement, not only low "
    "reporting propensity.",
    "- Reporting-gap estimates assume uniform pothole density per road mile, "
    "so they are model-dependent: an under-estimate where pavement is worse "
    "(Cook et al., 2024 find more potholes in lower-income Houston tracts) and "
    "an over-estimate where it is better — not a forecast.",
    "- All findings are tract-level associations; they do not describe the "
    "behavior of individual residents or households (ecological fallacy).",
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

stats_out = {
    "total_reports": int(overview[0]),
    "tract_matched_reports": int(overview[3]),
    "rate_reports": int(g["total_reports"].sum()),
    "year_min": overview[1][:4],
    "year_max": overview[2][:4],
    "coverage_start": coverage_start,
    "q1_median_rate": float(iq.loc["Q1 lowest-income", "reports_per_road_mile"]),
    "q4_median_rate": float(iq.loc["Q4 highest-income", "reports_per_road_mile"]),
    "q1_median_resident_rate": float(
        iq.loc["Q1 lowest-income", "resident_rpts_per_road_mile"]
    ),
    "q4_median_resident_rate": float(
        iq.loc["Q4 highest-income", "resident_rpts_per_road_mile"]
    ),
    "quartile_mwu_p": float(q_test["reports_per_road_mile"]),
    "no_internet_rho": round(float(sp_all.loc["pct_no_internet_hh", "rho"]), 2),
    "no_internet_rho_resident": round(
        float(sp_public.loc["pct_no_internet_hh", "rho"]), 2
    ),
    "no_internet_partial_rho": round(float(partial_all[0]), 2),
    "disadvantage_intercorr_lo": round(float(intercorr_lo), 2),
    "disadvantage_intercorr_hi": round(float(intercorr_hi), 2),
    "citywide_resident_rate": round(float(citywide_public_rate), 1),
    "resident_gap": int(round(total_gap)),
    "resident_gap_top15_pct": int(round(100 * top_gap / total_gap)),
    "coverage_years": round(float(coverage_years), 1),
    "nso_pct_north": float(nso_north),
    "nso_pct_south": float(nso_south),
    "median_repair_days": round(float(repair_days.median()), 1),
    "pct_repaired_within_week": int(round(100 * (repair_days <= 7).mean())),
    "phone_pct_q1": float(channel_mix.loc["Q1 lowest-income", "PHONE"]),
    "phone_pct_q4": float(channel_mix.loc["Q4 highest-income", "PHONE"]),
    "web_pct_q1": float(channel_mix.loc["Q1 lowest-income", "WEB"]),
}
os.makedirs(os.path.dirname(STATS_JSON), exist_ok=True)
with open(STATS_JSON, "w") as f:
    json.dump(stats_out, f, indent=2)
    f.write("\n")
print(f"Wrote {OUT_MD}\n")
print(report)
