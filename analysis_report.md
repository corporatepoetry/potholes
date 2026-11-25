# Pothole Reporting Analysis — Statistical Report

_Generated from `stl_potholes.db` by `generate_reports.py`._

## 1. Dataset overview

- **75,242** pothole reports, **2008-09-08 → 2026-11-19**
- **74,211** reports geocoded to a census tract (98.6%)
- **5.0%** of requests cancelled; mean repair time on non-cancelled requests: **34.0 days**

## 2. Reporting rate distribution

Reports per road mile (median across tracts): **118.8**; range 47.3–394.2 (~8× spread). Citywide exposure-normalized rate: 126.9 reports/mile.

Median reports/road-mile by tract income quartile:

| Income quartile | Tracts | Reports | Median rpts/road-mi | Mean % no-internet HH |
|---|---|---|---|---|
| Q1 lowest-income | 26 | 15587 | 94.1 | 27.0 |
| Q2 | 25 | 15010 | 113.7 | 21.3 |
| Q3 | 25 | 19322 | 140.6 | 9.6 |
| Q4 highest-income | 25 | 22687 | 156.0 | 6.3 |

## 3. Correlates of reporting behavior

Spearman rank correlation of tract `reports_per_road_mile` vs. access and demographic variables:

| Variable | Spearman ρ |
|---|---|
| median_hh_income | 0.362 |
| pct_below_poverty | -0.33 |
| pct_zero_vehicle_hh | -0.185 |
| pct_no_internet_hh | -0.414 |
| pct_nso_reported | -0.041 |

Positive ρ with income and negative ρ with poverty/no-internet/zero-vehicle indicates reporting gaps that track economic and digital-access barriers rather than (presumably) road condition alone.

Same correlations computed against the residential-only rate (`Residnl` reports per mile of S1400-class local street):

| Variable | Spearman ρ |
|---|---|
| median_hh_income | 0.146 |
| pct_below_poverty | -0.124 |
| pct_zero_vehicle_hh | -0.014 |
| pct_no_internet_hh | -0.199 |
| pct_nso_reported | 0.24 |

## 3a. Income vs. reporting behavior — significance tests

Spearman rank correlation of `median_hh_income` against the three headline metrics (two-sided p-values; n = tracts with both values):

| Metric | Spearman ρ | p-value | n |
|---|---|---|---|
| Underreporting risk | -0.362 | 2.01e-04 | 101 |
| Underreporting risk (residential) | -0.146 | 1.46e-01 | 101 |
| % reports from public | 0.444 | 3.22e-06 | 101 |

Negative ρ on the underreporting-risk metrics means higher-income tracts are *less* likely to be flagged (more reports per mile); positive ρ on `% reports from public` means wealthier tracts skew toward resident-initiated channels over city-staff canvassing.

## 3b. Street-class composition of reporting

CSB<sup>1</sup> classifies reports as `Residnl` / `Major St` / `Alley`; TIGER `MTFCC` codes give matching street mileage. Citywide:

| Class | Reports | Road miles | Reports/mile |
|---|---|---|---|
| Residential (S1400) | 41,173 | 499.2 | 82.5 |
| Major (S1100/S1200+ramps) | 25,605 | 75.1 | 341.1 |
| Alley (S1730) | 7,433 | 5.8 | 1272.5 |

Major-street mileage draws **341.1** reports/mile vs **82.5** on residential streets — a 4.1× differential. Major streets may genuinely carry more potholes (heavier traffic), so this ratio alone cannot prove underreporting — but tracts where the resid/major rate ratio is far below the citywide figure are strong candidates. The income/no-internet gradient also **weakens** on the residential-only rate (see §3), indicating part of the aggregate gradient reflected street-class mix; meanwhile `pct_nso_reported` flips **positive** (+0.24) — city canvassing is concentrated where resident reporting of residential defects lags.

Table restricted to the 24 tracts with ≥1 mile of major-class road (TIGER codes only ~75 mi as S1100/S1200; most arterials are S1400):

*Alley caveat: TIGER contains only ~6 mi of S1730 alleys (severe undercoverage — the city has far more alley mileage), so the alley rate is not comparable.*

| Tract | Resid rpts/resid-mi | Major rpts/major-mi | Resid/major ratio | Median income | % no-internet |
|---|---|---|---|---|---|
| 1256 | 35.0 | 310.9 | 0.11 | 75516 | 6.1 |
| 1268 | 123.7 | 1041.8 | 0.12 | 71649 | 10.0 |
| 1278 | 64.1 | 372.4 | 0.17 | 21678 | 32.1 |
| 1276 | 66.5 | 348.7 | 0.19 | 82431 | 6.8 |
| 1121 | 49.9 | 261.3 | 0.19 | 64651 | 7.1 |
| 1045 | 118.7 | 448.5 | 0.26 | 62917 | 3.3 |
| 1081 | 35.8 | 133.1 | 0.27 | 42438 | 21.2 |
| 1152 | 48.7 | 181.1 | 0.27 | 40060 | 18.8 |
| 1269 | 49.7 | 171.2 | 0.29 | 46205 | 26.0 |
| 1096 | 65.3 | 178.6 | 0.37 | 32102 | 26.3 |

## 4. Suspected underreporting — priority outreach areas

`outreach_priority` = mean of `underreporting_risk` (1 − percentile of reports/road-mile) and `barrier_index` (mean percentile of % below poverty, % zero-vehicle HH, % no-internet HH). High = few reports *and* strong access barriers.

| Tract | Reports | Rpts/road-mi | Est. gap | Median income | % no-internet | % below poverty | Priority |
|---|---|---|---|---|---|---|---|
| 1102 | 247 | 68.0 | 214 | 25781 | 43.3 | 26.3 | 0.909 |
| 1103 | 291 | 67.8 | 254 | 29167 | 37.6 | 36.9 | 0.899 |
| 1270 | 1089 | 63.9 | 1074 | 23988 | 21.3 | 54.0 | 0.893 |
| 1113 | 245 | 68.3 | 210 | 27870 | 37.9 | 29.1 | 0.881 |
| 1063 | 318 | 78.9 | 193 | 27656 | 38.7 | 34.6 | 0.88 |
| 1257 | 440 | 74.6 | 308 | 23879 | 12.3 | 46.8 | 0.856 |
| 1101 | 304 | 76.4 | 201 | 30081 | 28.8 | 39.6 | 0.849 |
| 1271 | 686 | 95.5 | 226 | 16529 | 39.7 | 38.0 | 0.84 |
| 1096 | 711 | 88.7 | 307 | 32102 | 26.3 | 37.0 | 0.816 |
| 1072 | 234 | 64.5 | 227 | 29726 | 20.1 | 29.9 | 0.814 |
| 1081 | 486 | 47.3 | 819 | 42438 | 21.2 | 45.7 | 0.811 |
| 1212 | 285 | 80.6 | 164 | 30054 | 28.9 | 23.2 | 0.79 |
| 1246 | 551 | 88.2 | 242 | 36925 | 26.0 | 25.8 | 0.777 |
| 1053 | 320 | 99.2 | 89 | 18656 | 26.1 | 31.1 | 0.768 |
| 1112 | 262 | 63.2 | 264 | 50250 | 16.0 | 24.5 | 0.747 |

**Headline:** if every tract reported at the citywide exposure rate, ~**11,523** additional reports would be expected across all tracts — **4,792 (42%) of that estimated shortfall sits in the 15 priority tracts above.** These are the tracts where promoting 311 reporting to the public is most likely to surface currently-invisible road defects.

Extremes for reference: lowest rate = tract 1081 (47.3/mi, median income $42,438); highest = tract 1051.98 (394.2/mi, $87,917).

## 5. North vs Central/South St. Louis (Delmar Divide)

| Region | Reports | Mean repair days | % cancelled | % reported by NSO staff |
|---|---|---|---|---|
| (unmatched neighborhood) | 4096 | 21.2 | 8.1 | 12.0 |
| Central/South | 49017 | 34.9 | 5.6 | 34.3 |
| North of Delmar | 22129 | 34.3 | 3.2 | 45.9 |

Notably, **45.9%** of North-of-Delmar reports were filed by NSO (city Neighborhood Stabilization Officer) staff vs 34.3% Central/South — a larger share of reports there comes from city canvassing rather than resident-initiated contact, consistent with a public-reporting gap.

## 6. Reports by year

| Year | Reports |
|---|---|
| 2008 | 2 |
| 2009 | 8 |
| 2010 | 12 |
| 2011 | 16 |
| 2012 | 10 |
| 2013 | 1634 |
| 2014 | 4171 |
| 2015 | 4421 |
| 2016 | 4301 |
| 2017 | 4312 |
| 2018 | 4709 |
| 2019 | 7329 |
| 2020 | 5434 |
| 2021 | 5325 |
| 2022 | 5696 |
| 2023 | 5581 |
| 2024 | 9758 |
| 2025 | 7236 |
| 2026 | 5287 |

Near-zero pre-2013 volumes reflect CSB data coverage onset rather than pothole-free years; treat trend analysis as 2013-onward.

## Caveats

- `reports_per_road_mile` assumes uniform road condition per mile of street; a low rate can reflect genuinely good pavement, not only low reporting propensity.
- Reporting-gap estimates compare each tract to the *citywide* rate and should be read as an upper bound, not a forecast.
- `outreach_priority` is a heuristic ranking for resource allocation, not a causal estimate of underreporting.

---

*<sup>1</sup> CSB: Citizens' Service Bureau — the City of St. Louis's 311-style intake and dispatch system for non-emergency service requests; every record in this dataset is a CSB service-request record.*
