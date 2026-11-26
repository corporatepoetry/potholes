# Annotated Bibliography

Sources in `sources/`, formatted in APA style (7th ed.).

---

Chatti, K., & Zaabar, I. (2012). *Estimating the effects of pavement
condition on vehicle operating costs* (NCHRP Report 720). Transportation
Research Board of the National Academies.

National Cooperative Highway Research Program report developing the
underlying models linking pavement roughness to vehicle operating costs
(fuel, tires, maintenance/repair). Provides the engineering-cost
framework for quantifying what poor pavement costs road users — the
direct analog of the report-gap / repair-cost framing used in this
project's analysis of underreporting. Methodologically it anchors the
assumption that pavement condition is an objective burden independent
of who reports it.

Cook, S. J., Zuhlke, S., & Saywitz, R. (2024). Potholes, 311 reports, and
a theory of heterogeneous resident demand for city services. *Policy
Studies Journal, 52*(3), 647–669. https://doi.org/10.1111/psj.12540

The most directly relevant source for this project. Using
Houston census-tract data, the authors show 311 pothole reports are
significantly *less* frequent in lower-income, higher-minority tracts
— even though those tracts have *more* potholes. This establishes
"heterogeneous resident demand": 311 report volume is a biased proxy
for underlying infrastructure need. Provides the theoretical basis for
the underreporting-risk metric in `map_reporting_rates.py` and for the
income/race correlations tested in `generate_reports.py`.

Graeff, E. (2018). *Evaluating civic technology design for citizen
empowerment* [Doctoral dissertation, Massachusetts Institute of
Technology]. MIT Program in Media Arts and Sciences.

Doctoral dissertation (advisor: Ethan Zuckerman) examining how civic
technology platforms — including 311-type reporting tools — shape
citizen engagement and whether they empower or merely extract data
from communities. Useful for interpreting the design side of CSB
reporting: channel choice, the assumptions embedded in intake
interfaces, and whether reporting systems serve residents or
administrators. Complements Offenhuber (2015) on system design.

Kontokosta, C., Hong, B., & Korsberg, K. (2017). Equity in 311
reporting: Understanding socio-spatial differentials in the propensity
to complain. *arXiv.* https://arxiv.org/abs/1710.02452

arXiv preprint (Bloomberg Data for Good Exchange) proposing a
two-step methodology for "propensity to complain": predict where
building violations exist (gradient-boosting model on NYC
housing/violation data), then compare actual 311 complaint volume
against predicted need to surface systematic underreporting by
socio-economic and demographic tract characteristics. This is the
methodological template mirrored by this project's
`reports_per_road_mile` + `underreporting_risk` approach — comparing
observed reporting to an exposure-normalized expectation rather than
taking raw report counts at face value.

Offenhuber, D. (2015). Infrastructure legibility — a comparative
analysis of open311-based citizen feedback systems. *Cambridge Journal
of Regions, Economy and Society, 8*(1), 93–112.
https://doi.org/10.1093/cjres/rsu001

Comparative spatial/grounded-theory analysis of Open311 feedback
systems in the Boston area, asking what assumptions about users are
embedded in system design, what motivates participation, and how
design choices constrain citizen-city interaction. Directly informs
interpretation of the `CALLERTYPE` channel variable in this dataset —
why public-initiated reports (WEB/PHONE/EMAIL) should be treated
differently from staff-initiated canvassing (NSO), and why report
composition varies by tract.

Okte, E., Boakye, J., & Behrend, M. (2024). A quantitative methodology
for measuring the social sustainability of pavement deterioration.
*Scientific Reports, 14*, 2112.
https://doi.org/10.1038/s41598-024-52655-7

Peer-reviewed methodology for quantifying the *social* pillar of
pavement sustainability — specifically, how road-condition impacts
fall disproportionately on environmental-justice (EJ) communities.
Using Massachusetts data, finds EJ communities are ~2× as likely to
live near poor-condition roads and bear ~2× the excess fuel cost on
commute trips. Supports this project's premise that pavement
deterioration burden and reporting capacity are spatially inequitable.

Potholes cost industry deeply. (2015, March 31). *Insurance Advocate,*
16–17.

Unsigned trade-press article summarizing a Trusted Choice / IIABA
survey: potholes cost consumers and insurers ≥$27 billion over 2009–2014;
half of car owners reported pothole damage; ~65% of repairs were paid
out-of-pocket, ~40% of repair bills exceeded $500, and only ~3% of
costs were covered by local authorities. Establishes the real-dollar
stakes of pothole damage and the extent to which costs are pushed onto
motorists rather than municipalities — context for why underreporting
has distributional consequences.

Waymo robotaxis have a side hustle: Reporting potholes. (2026, April 27).
*Automotive News, 101*(7244), 26.

Short news piece (via EBSCO) on a Waymo–Waze pilot using robotaxi
perception systems to detect potholes in San Francisco, Los Angeles,
Phoenix, Atlanta, and Austin, feeding findings to transportation
departments via Waze for Cities; ~500 potholes identified in pilot.
Illustrates the emerging automated/alternative detection channel that
could complement — or partially substitute for — 311-style resident
reporting, relevant to the project's framing of 311 data as an
incomplete measurement instrument.
