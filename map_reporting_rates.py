import json
import os
import shutil
import sqlite3
import pandas as pd
import geopandas as gpd
import folium
import branca.colormap as bcm
from branca.element import Element, Figure

DB_PATH = "stl_potholes.db"
OUT_HTML = "stl_reporting_rates_map.html"
STREET_EPSG = 2815  # NAD83(HARN) Missouri East, US feet — accurate lengths for STL
# Zoom-out applied to a ?tract= deep link, in Leaflet zoom levels below the
# tract's fitBounds zoom. 0 = tightest fit, 1 = half scale, 0.5 = ~70% scale.
# Requires zoom_snap=0 on the Map (fractional zoom) to take non-integer values.
SELECT_ZOOM_OFFSET = 0.125

# --- 1. Tract polygons --------------------------------------------------------
tracts = gpd.read_file("stl_tracts_shp/tl_2023_29_tract.shp")
tracts = tracts.loc[tracts["COUNTYFP"] == "510", ["GEOID", "NAME", "geometry"]]

# --- 2. Per-tract road miles (line/polygon intersection, not just segments) ---
roads = gpd.read_file("stl_roads_shp/tl_2023_29510_roads.shp").to_crs(STREET_EPSG)
tracts_ft = tracts.to_crs(STREET_EPSG)
pieces = gpd.overlay(
    roads[["geometry", "MTFCC"]], tracts_ft[["GEOID", "geometry"]],
    how="intersection", keep_geom_type=False,
)
pieces = pieces[pieces.geom_type.isin(["LineString", "MultiLineString"])]
pieces["len_mi"] = pieces.geometry.length / 5280
road_mi = pieces.groupby("GEOID")["len_mi"].sum().rename("road_miles").reset_index()

# Split mileage by road class so rates can be computed per class.
# MTFCC: S1100/S1200 primary & secondary, S1630/S1640 ramp/service -> "major";
# S1400/S1500 local neighborhood -> "resid"; S1730 alley; rest -> "other".
ROAD_CLASS = {
    "S1100": "major", "S1200": "major", "S1630": "major", "S1640": "major",
    "S1400": "resid", "S1500": "resid", "S1730": "alley",
}
pieces["road_class"] = pieces["MTFCC"].map(ROAD_CLASS).fillna("other")
class_mi = pieces.pivot_table(
    index="GEOID", columns="road_class", values="len_mi", aggfunc="sum"
).reset_index()
for c in ("major", "resid", "alley"):
    if c not in class_mi.columns:
        class_mi[c] = 0.0
class_mi = class_mi[["GEOID", "major", "resid", "alley"]].rename(
    columns={c: f"{c}_road_miles" for c in ("major", "resid", "alley")}
)

# --- 3. Report counts + ACS denominators --------------------------------------
conn = sqlite3.connect(DB_PATH)
reports = pd.read_sql(
    """SELECT tract_geoid AS GEOID, COUNT(*) AS total_reports,
              SUM(CASE WHEN DESCRIPTION LIKE '%Major%' THEN 1 ELSE 0 END)
                  AS major_reports,
              SUM(CASE WHEN DESCRIPTION LIKE '%Alley%' THEN 1 ELSE 0 END)
                  AS alley_reports,
              SUM(CASE WHEN DESCRIPTION LIKE '%Resid%' THEN 1 ELSE 0 END)
                  AS resid_reports,
              -- city-employee-initiated channels
              SUM(CASE WHEN CALLERTYPE IN ('NSO', 'INTERNAL', 'DEPT_REF')
                       THEN 1 ELSE 0 END) AS staff_reports,
              -- resident-initiated channels; NULL/INDETERMINATE/OTHER are
              -- unattributable and excluded from the pct_public denominator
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
    "SELECT GEOID, tract_name, total_pop, median_hh_income, "
    "poverty_universe, below_poverty, hh_vehicles_universe, zero_vehicle_hh, "
    "hh_internet_universe, no_internet_hh FROM stl_acs_demographics",
    conn,
)
year_min, year_max = conn.execute(
    "SELECT MIN(strftime('%Y', DATETIMEINIT)), "
    "       MAX(strftime('%Y', DATETIMEINIT)) FROM potholes"
).fetchone()
conn.close()
# ACS sentinel -666666666 = suppressed estimate; all pulled cols are
# counts/dollars so negatives are safe to NULL (3 tracts lack income data)
for c in acs.select_dtypes("number").columns:
    acs[c] = acs[c].where(acs[c] >= 0)

gdf = (
    tracts.merge(reports, on="GEOID", how="left")
    .merge(road_mi, on="GEOID", how="left")
    .merge(class_mi, on="GEOID", how="left")
    .merge(acs, on="GEOID", how="left")
)

# --- 4. Metrics ----------------------------------------------------------------
gdf["total_reports"] = gdf["total_reports"].fillna(0)
for c in ("major", "resid", "alley"):
    gdf[f"{c}_road_miles"] = gdf[f"{c}_road_miles"].fillna(0)
    gdf[f"{c}_reports"] = gdf[f"{c}_reports"].fillna(0)
gdf["staff_reports"] = gdf["staff_reports"].fillna(0)
gdf["public_reports"] = gdf["public_reports"].fillna(0)
gdf["road_miles"] = gdf["road_miles"].fillna(0)
gdf["reports_per_road_mile"] = gdf["total_reports"] / gdf["road_miles"].replace(0, pd.NA)
# Resident-channel demand rate: staff-initiated canvassing (NSO/INTERNAL/
# DEPT_REF) is excluded so it can't mask low resident reporting — this is the
# articulated-demand rate the underreporting metric is meant to capture
gdf["public_reports_per_road_mile"] = (
    gdf["public_reports"] / gdf["road_miles"].replace(0, pd.NA)
)
gdf["reports_per_1k_residents"] = gdf["total_reports"] / gdf["total_pop"] * 1000
gdf["pct_below_poverty"] = 100 * gdf["below_poverty"] / gdf["poverty_universe"]
gdf["pct_zero_vehicle_hh"] = 100 * gdf["zero_vehicle_hh"] / gdf["hh_vehicles_universe"]
gdf["pct_no_internet_hh"] = 100 * gdf["no_internet_hh"] / gdf["hh_internet_universe"]
# 1.0 = fewest resident-channel reports per road mile relative to all tracts
# -> suspected underreporting (total volume incl. staff canvassing would hide it)
gdf["underreporting_risk"] = 1 - gdf["public_reports_per_road_mile"].rank(pct=True)

# Class-specific exposure-normalized rates (holds street composition constant).
gdf["resid_rpts_per_resid_mile"] = pd.to_numeric(
    gdf["resid_reports"] / gdf["resid_road_miles"].replace(0, pd.NA),
    errors="coerce",
)
gdf["major_rpts_per_major_mile"] = pd.to_numeric(
    gdf["major_reports"] / gdf["major_road_miles"].replace(0, pd.NA),
    errors="coerce",
)
# <1 = residents report major-street potholes faster than their own blocks
gdf["resid_to_major_rate_ratio"] = pd.to_numeric(
    gdf["resid_rpts_per_resid_mile"] / gdf["major_rpts_per_major_mile"],
    errors="coerce",
)
gdf["resid_underreporting_risk"] = (
    1 - gdf["resid_rpts_per_resid_mile"].rank(pct=True)
)
# Share of reports filed via resident channels (web/phone/email/...) among
# reports whose caller type could be attributed to public vs city staff
identified = gdf["public_reports"] + gdf["staff_reports"]
gdf["pct_public"] = pd.to_numeric(
    100 * gdf["public_reports"] / identified.replace(0, pd.NA),
    errors="coerce",
)
# Only ~24 tracts have >= 1 mile of major-class road — mask unstable ratios
enough_major = gdf["major_road_miles"] >= 1.0
gdf.loc[
    ~enough_major, ["major_rpts_per_major_mile", "resid_to_major_rate_ratio"]
] = pd.NA

METRIC_COLS = [
    "total_reports", "road_miles", "reports_per_road_mile",
    "public_reports_per_road_mile",
    "reports_per_1k_residents", "median_hh_income", "pct_below_poverty",
    "pct_zero_vehicle_hh", "pct_no_internet_hh", "underreporting_risk",
    "resid_reports", "resid_road_miles", "resid_rpts_per_resid_mile",
    "resid_to_major_rate_ratio", "resid_underreporting_risk",
    "pct_public", "public_reports", "staff_reports",
]
for c in METRIC_COLS:
    gdf[c] = pd.to_numeric(gdf[c], errors="coerce").round(2)

gdf_ll = gdf.to_crs(4326)
for c in ["tract_name", "NAME"] + METRIC_COLS:
    gdf_ll[c] = gdf_ll[c].where(pd.notna(gdf_ll[c]), None)

TOOLTIP_FIELDS = ["NAME", "tract_name"] + METRIC_COLS
TOOLTIP_ALIASES = [
    "Tract", "Name", "Reports", "Road miles", "Reports/road mile",
    "Resident rpts/road mile",
    "Reports/1k residents", "Median HH income ($)", "% below poverty",
    "% zero-vehicle HH", "% no-internet HH", "Underreporting risk (0-1)",
    "Residential reports", "Residential road miles",
    "Resid. rpts/resid. mile", "Resid./major rate ratio",
    "Underreporting risk, resid. (0-1)", "% reports from public",
    "Public-channel reports", "Staff-channel reports",
]

# --- 5. Layered choropleth -------------------------------------------------------
# zoom_snap=0 enables fractional zoom so SELECT_ZOOM_OFFSET can be fractional
m = folium.Map(
    location=[38.627, -90.24], zoom_start=12, tiles=None, zoom_snap=0
)
folium.TileLayer("Esri.WorldStreetMap", name="Esri Streets").add_to(m)
folium.TileLayer("Esri.WorldImagery", name="Esri Satellite", show=False).add_to(m)

# Frame the initial view on the St. Louis tract extent (= city limits);
# total_bounds is [minx, miny, maxx, maxy] -> leaflet needs [[s, w], [n, e]]
minx, miny, maxx, maxy = gdf_ll.total_bounds
m.fit_bounds([[miny, minx], [maxy, maxx]])

LAYERS = [
    ("reports_per_road_mile", "Reports per road mile", "PuRd_09",
     "Reports per mile of street — LOW values flag candidate underreporting"),
    ("public_reports_per_road_mile", "Resident reports per road mile",
     "BuGn_09",
     "Resident-initiated reports per mile of street (staff channels "
     "excluded) — the articulated-demand rate behind the underreporting "
     "risk layer"),
    ("reports_per_1k_residents", "Reports per 1k residents", "Blues_09",
     "Engagement-style rate normalized by population"),
    ("total_reports", f"Total reports ({year_min}-{year_max})", "YlOrRd_09",
     "Raw 311 report counts"),
    ("underreporting_risk", "Underreporting risk", "Reds_09",
     "1 - percentile of resident-channel reports/road mile — staff "
     "canvassing excluded so it can't mask low resident demand (high = "
     "fewest resident reports given street network)"),
    ("resid_underreporting_risk", "Underreporting risk (residential)",
     "OrRd_09",
     "1 - percentile of residential rpts/resid. road mile (high = fewest "
     "reports given local-street network)"),
    ("resid_rpts_per_resid_mile", "Resid. reports / resid. road mile",
     "BuPu_09",
     "Residnl-class reports per mile of S1400 local street — isolates "
     "residential reporting from major-street mileage"),
    ("median_hh_income", "Median household income ($)", "YlGn_09",
     "Context layer — compare against underreporting risk"),
    ("pct_public", "% reports from public", "RdYlGn_09",
     "Share of channel-identified reports filed by residents; city-staff "
     "channels (NSO, INTERNAL, DEPT_REF) make up the rest — LOW values flag "
     "staff-driven reporting where resident 311 engagement lags"),
]

legends = []
layer_vars = {}  # display name -> folium JS var name, for exclusivity logic
for col, name, palette, caption in LAYERS:
    vals = gdf_ll[col].dropna()
    vmin, vmax = vals.min(), vals.max()
    cmap = getattr(bcm.linear, palette).scale(vmin, vmax)

    def style(feat, col=col, cmap=cmap):
        v = feat["properties"][col]
        if v is None:
            return {"fillColor": "#cccccc", "fillOpacity": 0.4, "color": "#555", "weight": 0.5}
        return {"fillColor": cmap(v), "fillOpacity": 0.75, "color": "#333", "weight": 0.5}

    # control=False -> hidden from Leaflet control; driven by custom radio panel
    fg = folium.FeatureGroup(
        name=name, show=(col == "reports_per_road_mile"), control=False
    )
    fg.add_child(
        folium.GeoJson(
            gdf_ll.to_json(),
            style_function=style,
            tooltip=folium.GeoJsonTooltip(
                fields=TOOLTIP_FIELDS, aliases=TOOLTIP_ALIASES, sticky=False
            ),
        )
    )
    m.add_child(fg)
    layer_vars[name] = fg.get_name()

    # Sample the colormap for a CSS-gradient legend (branca legends don't
    # support per-layer toggling and crash if attached to a FeatureGroup)
    grad = ", ".join(cmap(vmin + (vmax - vmin) * t / 10) for t in range(11))
    legends.append((name, grad, caption, vmin, vmax, col == "reports_per_road_mile"))

folium.LayerControl(collapsed=False).add_to(m)

# --- Per-layer HTML legends that toggle with the layer control -------------------
legend_html = ""
legend_ids = {}
for i, (name, grad, caption, vmin, vmax, show) in enumerate(legends):
    lid = f"metric-legend-{i}"
    legend_ids[name] = lid
    legend_html += (
        f'<div id="{lid}" style="display:{"block" if show else "none"};'
        "position:fixed;bottom:20px;left:12px;z-index:9999;"
        "background:rgba(255,255,255,0.92);padding:8px 10px;border-radius:4px;"
        'box-shadow:0 1px 5px rgba(0,0,0,0.35);font:12px/1.4 sans-serif;max-width:260px;">'
        f'<div style="font-weight:bold;">{name}</div>'
        f'<div style="width:220px;height:10px;background:linear-gradient(to right,{grad});"></div>'
        f'<div style="display:flex;justify-content:space-between;width:220px;">'
        f"<span>{vmin:,.0f}</span><span>{vmax:,.0f}</span></div>"
        f'<div style="font-size:10px;color:#555;">{caption}</div></div>'
    )

# Custom radio-button metric selector. Leaflet's control hardcodes checkboxes
# for overlays and its overlayadd/e.name events proved unreliable for enforcing
# exclusivity, so the choropleths are excluded from it (control=False above)
# and this panel drives add/removeLayer directly. Basemaps remain on the
# standard control's base-layer radio.
default_idx = next(i for i, l in enumerate(legends) if l[5])
metric_items = ",\n".join(
    f"    {{name: {json.dumps(name)}, layer: {layer_vars[name]}, "
    f'legend: {json.dumps(f"metric-legend-{i}")}}}'
    for i, (name, grad, caption, vmin, vmax, show) in enumerate(legends)
)
radio_inputs = [
    '<label><div class="leaflet-control-layers-selector">'
    '<input type="radio" name="metric-layer" value="-1"><span> None</span>'
    "</div></label>"
]
for i, (name, grad, caption, vmin, vmax, show) in enumerate(legends):
    checked = " checked" if i == default_idx else ""
    radio_inputs.append(
        '<label><div class="leaflet-control-layers-selector">'
        f'<input type="radio" name="metric-layer" value="{i}"{checked}>'
        f"<span> {name}</span></div></label>"
    )
radio_html_json = json.dumps("".join(radio_inputs))

toggle_js = """
<script>
document.addEventListener("DOMContentLoaded", function() {
    var MAP = __MAP__;
    var metricList = [
__METRIC_ITEMS__
];
    var ctrl = L.control({position: "topright"});
    ctrl.onAdd = function() {
        var div = L.DomUtil.create(
            "div", "leaflet-control-layers leaflet-control-layers-expanded"
        );
        div.innerHTML =
            '<div class="leaflet-control-layers-separator"></div>' +
            __RADIO_HTML__;
        L.DomEvent.disableClickPropagation(div);
        L.DomEvent.disableScrollPropagation(div);
        return div;
    };
    MAP.addControl(ctrl);
    document.querySelectorAll('input[name="metric-layer"]').forEach(
        function(r) {
            r.addEventListener("change", function() {
                var idx = parseInt(r.value, 10);
                metricList.forEach(function(item, i) {
                    if (i === idx && !MAP.hasLayer(item.layer)) {
                        MAP.addLayer(item.layer);
                    }
                    if (i !== idx && MAP.hasLayer(item.layer)) {
                        MAP.removeLayer(item.layer);
                    }
                    document.getElementById(item.legend).style.display =
                        i === idx ? "block" : "none";
                });
            });
        }
    );
});
</script>
"""
toggle_js = (
    toggle_js.replace("__MAP__", m.get_name())
    .replace("__METRIC_ITEMS__", metric_items)
    .replace("__RADIO_HTML__", radio_html_json)
)

# Deep-link support: ?tract=<NAME> highlights that census tract — a
# white-cased dashed outline drawn above the active choropleth, a label,
# and a zoom to its bounds. Every metric layer carries identical features,
# so scanning whichever layer is on the map finds the polygon. Inert when
# no ?tract= param is present.
select_js = """
<script>
document.addEventListener("DOMContentLoaded", function() {
    var MAP = __MAP__;
    var tract = new URLSearchParams(window.location.search).get("tract");
    if (!tract) { return; }
    var match = null;
    function scan(layer) {
        if (match) { return; }
        var f = layer.feature;
        if (f && f.properties && String(f.properties.NAME) === tract) {
            match = f;
            return;
        }
        if (layer.eachLayer) { layer.eachLayer(scan); }
    }
    MAP.eachLayer(scan);
    if (!match) {
        console.warn("No census tract named '" + tract + "' on this map");
        return;
    }
    var casing = L.geoJson(match, {
        interactive: false,
        style: {color: "#ffffff", weight: 7, opacity: 0.9, fill: false}
    }).addTo(MAP);
    L.geoJson(match, {
        interactive: false,
        style: {color: "#d81159", weight: 3.5, dashArray: "6 4", fill: false}
    }).addTo(MAP);
    // Label anchored at the midpoint of the tract's east edge, offset right
    // so it sits beside the polygon rather than over it
    L.tooltip({
        permanent: true, direction: "right", offset: [10, 0],
        className: "tract-select-label"
    }).setLatLng([
        casing.getBounds().getCenter().lat,
        casing.getBounds().getEast()
    ])
      .setContent("Tract " + tract + " (selected)")
      .addTo(MAP);
    MAP.fitBounds(casing.getBounds().pad(0.4));
    // SELECT_ZOOM_OFFSET zoom levels below the tight fit — each level = 50%
    // scale. Requires zoomSnap: 0 on the map for fractional values.
    MAP.setZoom(MAP.getZoom() - __ZOOM_OFFSET__);
});
</script>
"""
select_js = (
    select_js.replace("__MAP__", m.get_name())
    .replace("__ZOOM_OFFSET__", str(SELECT_ZOOM_OFFSET))
)

# get_root() is typed as Element, but for a Map it's always the Figure that
# owns the .html container — narrow the type for the checker.
root = m.get_root()
assert isinstance(root, Figure)
root.html.add_child(Element(legend_html + toggle_js + select_js))

m.save(OUT_HTML)
print(f"Saved {OUT_HTML}")

# The site serves the map from /maps — keep the public copy in sync so it
# can't drift from the regenerated root file (they diverged when copied by
# hand).
os.makedirs("public/maps", exist_ok=True)
shutil.copy(OUT_HTML, os.path.join("public/maps", OUT_HTML))

# --- 6. Console summary ---------------------------------------------------------
g = gdf.sort_values("reports_per_road_mile")
print("\nTracts flagged for potential underreporting (lowest reports/road mile):")
print(
    g[["NAME", "total_reports", "road_miles", "reports_per_road_mile",
       "median_hh_income", "pct_no_internet_hh"]]
    .head(8)
    .to_string(index=False)
)
print("\nHighest reports/road mile for comparison:")
print(g[["NAME", "total_reports", "reports_per_road_mile", "median_hh_income"]].tail(5).to_string(index=False))
