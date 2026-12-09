# Pothole Reporting Analysis — Statistical Report

_Generated from `stl_potholes.db` by `generate_reports.py`._

## 1. Dataset overview

- **71,844** pothole reports, **2008-09-08 → 2026-11-19**
- **70,819** reports geocoded to a census tract (98.6%)
- **5.0%** of requests cancelled; mean repair time on non-cancelled requests: **33.3 days**
- **67,299** non-cancelled, tract-matched reports enter the per-tract rate calculations
- Median repair time **11.1 days** (39% within a week; 90th percentile 95 days)
- Full CSB coverage begins in **2013**; earlier years hold only 47 reports

## 2. Reporting rate distribution

Reports per road mile (median across tracts): **109.7**; range 42.6–330.1 (~8× spread). Citywide exposure-normalized rate: 115.1 reports/mile (resident channels only: 52.4).

Median reports/road-mile by tract income quartile:

| Income quartile | Tracts | Reports | Median rpts/road-mi | Median resident rpts/road-mi | Mean % no-internet HH |
|---|---|---|---|---|---|
| Q1 lowest-income | 26 | 14408 | 90.3 | 28.4 | 27.0 |
| Q2 | 25 | 13873 | 105.7 | 44.5 | 21.3 |
| Q3 | 25 | 17412 | 125.6 | 59.9 | 9.6 |
| Q4 highest-income | 25 | 20123 | 142.3 | 66.4 | 6.3 |

Mann–Whitney test, lowest- vs highest-income quartile: p = 4.1e-04 (all reports), p = 1.3e-06 (resident reports only).

Resident-channel mix by income quartile (% of resident-initiated reports):

| Income quartile | % phone | % web | % other |
|---|---|---|---|
| Q1 lowest-income | 40.5 | 54.7 | 4.8 |
| Q2 | 40.1 | 54.7 | 5.2 |
| Q3 | 24.6 | 68.1 | 7.4 |
| Q4 highest-income | 18.5 | 72.1 | 9.4 |

Phone accounts for 40.5% of resident reports in the lowest-income quartile vs 18.5% in the highest; web is the largest resident channel in every quartile.

## 3. Correlates of reporting behavior

Spearman rank correlation of tract `reports_per_road_mile` vs. access and demographic variables (Holm adjustment within each table):

| Variable | Spearman ρ | p-value | Holm-adjusted p | n |
|---|---|---|---|---|
| median_hh_income | 0.347 | 3.76e-04 | 1.88e-03 | 101 |
| pct_below_poverty | -0.312 | 1.28e-03 | 3.85e-03 | 104 |
| pct_zero_vehicle_hh | -0.152 | 1.22e-01 | 2.45e-01 | 104 |
| pct_no_internet_hh | -0.396 | 3.18e-05 | 1.91e-04 | 104 |
| pct_nonwhite | -0.342 | 3.77e-04 | 1.88e-03 | 104 |
| pct_nso_reported | 0.057 | 5.66e-01 | 5.66e-01 | 104 |

After Holm correction, the all-channel rate is significantly associated with `median_hh_income`, `pct_below_poverty`, `pct_no_internet_hh`, `pct_nonwhite` (signs as shown). These are **tract-level associations**: they do not show that individual low-income or offline households report less (ecological fallacy), and they cannot rule out differences in road condition. The disadvantage measures are also highly intercorrelated (|ρ| 0.62–0.80), so the table cannot isolate which barrier matters: holding income constant, the no-internet partial ρ is -0.248 (p = 1.23e-02, n = 101).

Same correlations computed against the residential-only rate (`Residnl` reports per mile of S1400-class local street):

| Variable | Spearman ρ | p-value | Holm-adjusted p | n |
|---|---|---|---|---|
| median_hh_income | 0.106 | 2.91e-01 | 1.00e+00 | 101 |
| pct_below_poverty | -0.086 | 3.83e-01 | 1.00e+00 | 104 |
| pct_zero_vehicle_hh | 0.028 | 7.76e-01 | 1.00e+00 | 104 |
| pct_no_internet_hh | -0.166 | 9.23e-02 | 4.62e-01 | 104 |
| pct_nonwhite | -0.023 | 8.17e-01 | 1.00e+00 | 104 |
| pct_nso_reported | 0.326 | 7.20e-04 | 4.32e-03 | 104 |

Same correlations against the resident-channel rate (`public_reports_per_road_mile`, the basis of `underreporting_risk`):

| Variable | Spearman ρ | p-value | Holm-adjusted p | n |
|---|---|---|---|---|
| median_hh_income | 0.561 | 1.07e-09 | 3.51e-09 | 101 |
| pct_below_poverty | -0.556 | 8.78e-10 | 3.51e-09 | 104 |
| pct_zero_vehicle_hh | -0.505 | 4.71e-08 | 9.41e-08 | 104 |
| pct_no_internet_hh | -0.622 | 1.78e-12 | 8.89e-12 | 104 |
| pct_nonwhite | -0.703 | 8.92e-17 | 5.35e-16 | 104 |
| pct_nso_reported | -0.458 | 1.03e-06 | 1.03e-06 | 104 |

Holding income constant, the no-internet partial ρ on this rate is -0.357 (p = 2.51e-04). `pct_nso_reported` has ρ = -0.458 (Holm p = 1.0e-06): city canvassing is concentrated where resident reporting lags — consistent with Cook et al. (2024), who treat proactive city servicing as a proxy for need.

## 3a. Income vs. reporting behavior — significance tests

Spearman rank correlation of `median_hh_income` against the three headline metrics (two-sided p-values; n = tracts with both values):

| Metric | Spearman ρ | p-value | n |
|---|---|---|---|
| Underreporting risk | -0.561 | 1.07e-09 | 101 |
| Underreporting risk (residential) | -0.106 | 2.91e-01 | 101 |
| % reports from public | 0.423 | 1.03e-05 | 101 |

Negative ρ on `underreporting_risk` means higher-income tracts are *less* likely to be flagged (more resident reports per mile); positive ρ on `% reports from public` means wealthier tracts skew toward resident-initiated channels over city-staff canvassing. The residential-only version is not statistically distinguishable from zero (p = 0.29), so the income link holds for the all-street metric only.

## 3b. Street-class composition of reporting

CSB<sup>1</sup> classifies reports as `Residnl` / `Major St` / `Alley`; TIGER `MTFCC` codes give matching street mileage. Citywide:

| Class | Reports | Road miles | Reports/mile |
|---|---|---|---|
| Residential (S1400) | 37,907 | 499.2 | 75.9 |
| Major (S1100/S1200+ramps) | 22,462 | 75.1 | 299.3 |
| Alley (S1730) | 6,930 | 5.8 | 1186.4 |

Major-street mileage draws **299.3** reports/mile vs **75.9** on residential streets — a 3.9× differential. Major streets may genuinely carry more potholes (heavier traffic), so this ratio alone cannot prove underreporting. Tracts with a resid/major ratio far below the citywide figure are candidates for residential underreporting, but this metric does not track the income gradient (ρ with median income = -0.33, p = 0.11, n = 24); 5 of the 10 lowest-ratio tracts below have above-median income. The income/no-internet gradient also **weakens** on the residential-only rate (see §3), indicating part of the aggregate gradient reflected street-class mix. `pct_nso_reported` moves from +0.06 on the aggregate rate to +0.33 residential-only, but that rise is partly mechanical — NSO reports are counted inside the residential numerator — so the resident-channel test in §3 is the valid one.

Table restricted to the 24 tracts with ≥1 mile of major-class road (TIGER codes only ~75 mi as S1100/S1200; most arterials are S1400):

*Alley caveat: TIGER contains only ~6 mi of S1730 alleys (severe undercoverage — the city has far more alley mileage), so the alley rate is not comparable.*

| Tract | Resid rpts/resid-mi | Major rpts/major-mi | Resid/major ratio | Median income | % no-internet |
|---|---|---|---|---|---|
| <a href="/maps/stl_reporting_rates_map.html?tract=1256">1256</a> | 30.9 | 291.4 | 0.11 | 75516 | 6.1 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1268">1268</a> | 110.8 | 731.0 | 0.15 | 71649 | 10.0 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1278">1278</a> | 59.8 | 323.8 | 0.18 | 21678 | 32.1 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1121">1121</a> | 46.1 | 246.5 | 0.19 | 64651 | 7.1 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1276">1276</a> | 57.6 | 284.0 | 0.2 | 82431 | 6.8 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1152">1152</a> | 41.8 | 166.2 | 0.25 | 40060 | 18.8 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1269">1269</a> | 44.3 | 160.1 | 0.28 | 46205 | 26.0 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1045">1045</a> | 109.8 | 388.0 | 0.28 | 62917 | 3.3 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1081">1081</a> | 33.4 | 107.6 | 0.31 | 42438 | 21.2 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1096">1096</a> | 59.7 | 157.6 | 0.38 | 32102 | 26.3 |

## 3c. Spatial dependence & small denominators

Moran's I (queen contiguity, row-standardized weights, 999 permutations):

| Metric | Moran's I | Permutation p |
|---|---|---|
| Reports / road mile | 0.382 | 0.001 |
| Resident reports / road mile | 0.502 | 0.001 |
| Underreporting risk | 0.565 | 0.001 |

Neighboring tracts have similar values (I = 0.38–0.56). Every p-value above treats the 104 tracts as independent, so the effective sample size is smaller and **those p-values are overstated**; read them as descriptive, not confirmatory.

Spread of `reports_per_road_mile` by tract road-mile tercile:

| Road-mile tercile | Tracts | Median rpts/road-mi | SD |
|---|---|---|---|
| Fewest road miles | 35 | 109.8 | 55.3 |
| Middle | 34 | 113.1 | 41.7 |
| Most road miles | 35 | 105.5 | 40.3 |

Rates in the tracts with the fewest road miles are noisier (SD 55.3 vs 40.3), and percentile ranks weight every tract equally — treat individual small-tract rankings in §4 with caution.

## 4. Suspected underreporting — priority outreach areas

`outreach_priority` = mean of `underreporting_risk` (1 − percentile of *resident-channel* reports/road-mile — staff-initiated NSO/INTERNAL/DEPT_REF reports excluded so city canvassing can't mask low resident demand) and `barrier_index` (mean percentile of % below poverty, % zero-vehicle HH, % no-internet HH). High = few resident reports *and* strong access barriers.

| Tract | Reports | Resident rpts/mi | Est. gap | Median income | % no-internet | % below poverty | Priority |
|---|---|---|---|---|---|---|---|
| <a href="/maps/stl_reporting_rates_map.html?tract=1271">1271</a> | 659 | 19.1 | 239 | 16529 | 39.7 | 38.0 | 0.946 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1063">1063</a> | 308 | 14.2 | 154 | 27656 | 38.7 | 34.6 | 0.938 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1113">1113</a> | 233 | 12.8 | 142 | 27870 | 37.9 | 29.1 | 0.91 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1102">1102</a> | 218 | 22.0 | 110 | 25781 | 43.3 | 26.3 | 0.899 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1103">1103</a> | 283 | 24.5 | 120 | 29167 | 37.6 | 36.9 | 0.865 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1212">1212</a> | 278 | 16.1 | 128 | 30054 | 28.9 | 23.2 | 0.848 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1257">1257</a> | 422 | 25.8 | 157 | 23879 | 12.3 | 46.8 | 0.841 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1101">1101</a> | 288 | 26.4 | 103 | 30081 | 28.8 | 39.6 | 0.84 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1105">1105</a> | 594 | 26.2 | 106 | 28229 | 32.3 | 23.4 | 0.832 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1072">1072</a> | 225 | 14.6 | 137 | 29726 | 20.1 | 29.9 | 0.819 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1123">1123</a> | 417 | 22.4 | 103 | 31765 | 16.4 | 27.7 | 0.817 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1270">1270</a> | 972 | 29.5 | 390 | 23988 | 21.3 | 54.0 | 0.816 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1064">1064</a> | 450 | 27.3 | 111 | 36000 | 15.4 | 32.1 | 0.8 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1081">1081</a> | 438 | 15.2 | 383 | 42438 | 21.2 | 45.7 | 0.796 |
| <a href="/maps/stl_reporting_rates_map.html?tract=1062">1062</a> | 275 | 19.4 | 102 | 24219 | 8.7 | 63.6 | 0.793 |

**Headline:** if every tract's residents reported at the citywide resident-channel exposure rate (52.4/mile), ~**5,746** additional resident reports would be expected across all tracts over ~14 years of full CSB coverage (~414/yr) — **2,485 (43%) of that estimated shortfall sits in the 15 priority tracts above.** That share is partly by construction, since priority is ranked partly on the same low resident rate that produces the gap; ranking on access barriers alone, the top 15 tracts hold 20%. If pothole density per road mile is similar across tracts, these are the tracts where promoting 311 reporting to the public is most likely to surface currently-invisible road defects.

Extremes for reference (all-channel rate): lowest rate = tract <a href="/maps/stl_reporting_rates_map.html?tract=1081">1081</a> (42.6/mi, median income $42,438); highest = tract <a href="/maps/stl_reporting_rates_map.html?tract=1051.98">1051.98</a> (330.1/mi, $87,917).

## 5. North vs Central/South St. Louis (Delmar Divide)

| Region | Reports | Mean repair days | % cancelled | % reported by NSO staff |
|---|---|---|---|---|
| (unmatched neighborhood) | 3960 | 20.8 | 8.1 | 12.3 |
| Central/South | 46579 | 34.2 | 5.6 | 35.5 |
| North of Delmar | 21305 | 33.5 | 3.2 | 46.5 |

Notably, **46.5%** of North-of-Delmar reports were filed by NSO (city Neighborhood Stabilization Officer) staff vs 35.5% Central/South — a larger share of reports there comes from city canvassing rather than resident-initiated contact. That is consistent with a public-reporting gap, but it may also reflect where NSO chooses to deploy staff; the data cannot separate the two.

## 6. Reports by year

| Year | Reports |
|---|---|
| 2008 | 2 |
| 2009 | 8 |
| 2010 | 12 |
| 2011 | 15 |
| 2012 | 10 |
| 2013 | 1614 |
| 2014 | 4105 |
| 2015 | 4395 |
| 2016 | 4282 |
| 2017 | 4294 |
| 2018 | 4681 |
| 2019 | 7206 |
| 2020 | 5396 |
| 2021 | 5248 |
| 2022 | 5565 |
| 2023 | 5374 |
| 2024 | 8611 |
| 2025 | 6178 |
| 2026 | 4848 |

Near-zero pre-2013 volumes reflect CSB data coverage onset rather than pothole-free years; treat trend analysis as 2013-onward.

## Caveats

- `reports_per_road_mile` assumes uniform road condition per mile of street; a low rate can reflect genuinely good pavement, not only low reporting propensity.
- Reporting-gap estimates assume uniform pothole density per road mile, so they are model-dependent: an under-estimate where pavement is worse (Cook et al., 2024 find more potholes in lower-income Houston tracts) and an over-estimate where it is better — not a forecast.
- All findings are tract-level associations; they do not describe the behavior of individual residents or households (ecological fallacy).
- `outreach_priority` is a heuristic ranking for resource allocation, not a causal estimate of underreporting.

---

*<sup>1</sup> CSB: Citizens' Service Bureau — the City of St. Louis's 311-style intake and dispatch system for non-emergency service requests; every record in this dataset is a CSB service-request record.*
