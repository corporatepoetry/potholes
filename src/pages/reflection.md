---
layout: ../layouts/MarkdownLayout.astro
---

# Tooling and Methods Used

The implementation of this project involved considerable use of third-party resources:

- [**Devin Desktop**](https://devin.ai/desktop) — Used for base website generation (I wanted greater control over the output product and access to more sophisticated facilities than Google Sites or another online provider would've provided). This enabled the employment of LLMs (in this case, I did the majority of work using [Cognition AI's SWE-2 High model](https://cognition.com/blog/swe-2), an inexpensive LLM optimized for software engineering).
- [**JetBrains WebStorm**](https://www.jetbrains.com/webstorm/) — An integrated development environment (IDE) for web development projects, which I used in concert with Cognition AI's [Windsurf plugin](https://plugins.jetbrains.com/plugin/20540-windsurf-plugin-for-python-js-java-go--/) (using the aforementioned SWE-2 model).
- [**Astro**](https://astro.build/) — The web framework used to deliver the content, served via [Node.js](https://nodejs.org/en) in a [Docker](https://www.docker.com/) container.
- [**AstroWind**](https://github.com/arthelokyo/astrowind) — Base website template, which appeared to be a good fit for this project. I'm pleased with the results.
- [**Claude Opus 5.5**](https://www.anthropic.com/claude/opus) — Used as a second arbiter/reviewer of the output from the SWE-2 model used to produce the base interactive map and statistical reporting.
- [**SQLite**](https://www.sqlite.org/) — The database used to store/query the US Census and St. Louis City pothole data (a perfect fit for this project, which didn't involve massive amounts of data or require a multi-user database environment).

The data analysis and interactive map generation involved the tooling above; using it, I had SWE-2 build out the "core" Astro/AstroWind website, based on my introductory essay, along with the outputs of my Python-generated statistical report, then integrated the interactive map produced from St. Louis City and U.S. Census data, edited/inserted text where applicable, embedded the funny video and hero images, my sources, and generally iterated on this to produce the final result.

---

# AI/LLM Usage

As noted above, LLMs were used throughout this project. I interpreted the assignment description's admonition regarding the use of generative AI to apply to non-technical elements only (read: the English-language components); modern software engineering (including websites) typically involves substantial use of these tools, and I felt that my chosen methodology of using LLMs for statistical analysis and website code generation would produce a superior final product to what I might have created using a "Google Sites"–style, template-based approach, by allowing me to leverage my existing technical knowledge and workflows. Ultimately, I believe my use of generative AI in this project is a good-faith application of the available technology to produce the best results, given a student's limited time. My general apprehension regarding LLM usage for human expression has already been presented in my Unit 2 essay; however, I'm a firm believer in their utility in technical contexts—specifically, for computer language generation, database preparation, etc. (the way I've used them here).

<a id="report-verbiage"></a>To be very clear: the statistical report's verbiage is not my own. I've embedded [programmatically-generated](https://github.com/corporatepoetry/potholes/blob/master/generate_reports.py) [report results](https://github.com/corporatepoetry/potholes/blob/master/analysis_report.md), based on the referenced primary source data, in the *Data & Findings* page, starting with all contents after (and including) the "Pothole Reporting Analysis — Statistical Report" heading. This is intended as neutral informational content, and I feel any effort to *convince* the audience would strain credibility in this context. The data and results themselves are meant to be persuasive, and I saw no need to alter the programmatic output, which serves its intended purpose.

Further, detailed explication on the prompts used can be provided upon request. All project code can be found at its [Github project page](https://github.com/corporatepoetry/potholes) (while I haven't open-sourced it, the code is freely available/visible nonetheless). Additionally, most of the (non-code) website materials originated with Word documents; these can be provided upon request as well.

---

<div class="works-cited">

# Works Cited

## Primary Sources

- <a id="cite-csb"></a>City of St. Louis. (n.d.). _Citizens' Service Bureau (CSB) service requests_ [Data set]. City of St. Louis Open Data. Retrieved November 19, 2026, from https://www.stlouis-mo.gov/data/upload/data-files/csb.zip
- <a id="cite-acs"></a>U.S. Census Bureau. (2023a). _American Community Survey 2018–2022 5-year estimates_ [Data set]. U.S. Department of Commerce. https://api.census.gov/data/2022/acs/acs5
- <a id="cite-tiger-roads"></a>U.S. Census Bureau. (2023b). _TIGER/Line shapefiles: 2023 all roads (St. Louis City, MO)_ [Data set]. U.S. Department of Commerce. https://www2.census.gov/geo/tiger/TIGER2023/ROADS/tl_2023_29510_roads.zip
- <a id="cite-tiger-tracts"></a>U.S. Census Bureau. (2023c). _TIGER/Line shapefiles: 2023 census tracts (Missouri)_ [Data set]. U.S. Department of Commerce. https://www2.census.gov/geo/tiger/TIGER2023/TRACT/tl_2023_29_tract.zip

## Secondary Sources

- <a id="cite-chatti-zaabar"></a>Chatti, K., & Zaabar, I. (2012). _Estimating the effects of pavement condition on vehicle operating costs_ (NCHRP Report 720). Transportation Research Board. https://doi.org/10.17226/22808
- <a id="cite-cook"></a>Cook, S. J., Zuhlke, S., & Saywitz, R. (2024). Potholes, 311 reports, and a theory of heterogeneous resident demand for city services. _Policy Studies Journal, 52_(3), 647–669. https://doi.org/10.1111/psj.12540
- <a id="cite-graeff"></a>Graeff, E. (2018). _Evaluating civic technology design for citizen empowerment_ [Doctoral dissertation, Massachusetts Institute of Technology]. DSpace@MIT. https://hdl.handle.net/1721.1/119609
- <a id="cite-kontokosta"></a>Kontokosta, C., Hong, B., & Korsberg, K. (2017). _Equity in 311 reporting: Understanding socio-spatial differentials in the propensity to complain_. arXiv. https://doi.org/10.48550/arXiv.1710.02452
- <a id="cite-offenhuber"></a>Offenhuber, D. (2014). Infrastructure legibility: A comparative analysis of Open311-based citizen feedback systems. _Cambridge Journal of Regions, Economy and Society, 8_(1), 93–112. https://doi.org/10.1093/cjres/rsu001<sup><a id="fnref-offenhuber" href="#fn-offenhuber">1</a></sup>
- <a id="cite-okte"></a>Okte, E., Boakye, J., & Behrend, M. (2024). A quantitative methodology for measuring the social sustainability of pavement deterioration. _Scientific Reports, 14_, 2112. https://doi.org/10.1038/s41598-024-52655-7
- <a id="cite-insurance-advocate"></a>Potholes cost industry deeply. (2015, March 31). _Insurance Advocate_, 16–17.
- <a id="cite-waymo"></a>Waymo robotaxis have a side hustle: Reporting potholes. (2026, April 27). _Automotive News, 101_ (7244), 26.

<ol class="footnotes">
  <li id="fn-offenhuber">This source can be accessed via UMSL Libraries at <a href="https://research.ebsco.com/c/whjebw/viewer/pdf/6xocpcizu5">https://research.ebsco.com/c/whjebw/viewer/pdf/6xocpcizu5</a> (to fulfill requirement that one scholarly source be found via UMSL library databases).
</ol>

</div>

---

# Reflection

This was an interesting—and sometimes frustrating—project for me, as it involved a wild mix of elements with which I have varying degrees of comfort, and for which I feel time limitations necessarily meant some sacrifices in the quality of the final product.

As a sometimes-developer (I work in IT), I'm continually surprised by the pace of development in certain areas. For content delivery, I decided to experiment with a web technology I've never used before and settled upon Astro. I feel this was a good choice, as it paired quite well with LLM-based tooling for essentially automating many of the technical aspects, allowing me to focus on the "English class" elements. Additionally, it was easily deployed from my "LAN server" (which I use for home automation, CCTV, password management, and various other functions—everyone should have one!), and it is being served from that platform through my "personal" domain ("interzone.lol").

I'm pleased with the overall look of the site, and I think I did pretty well with the primary research, and resulting interactive map, particularly given the time constraints.

Were I to attempt to progress this beyond a classroom project, I really think it could take on legs by virtue of exploiting another facility available to us in the 21st century: open/crowdsourcing. To advance this into actual results, open-sourcing the project could provide the following advantages:

- **Refinement of the statistical analysis.** While I'm proud of the results I've been able to produce here, I'm no expert, and there may be (likely *are*) deficiencies in my analysis, both in terms of correctness and completeness. The involvement of actual experts could elevate this from a "rush" student project by reinforcing and improving the analysis and providing more actionable insights for municipal authorities.
- **Additional involvement.** The project itself could become a hub for engagement and discussion, turning this into a true community exercise, which it necessarily must be to produce meaningful results.
- **Expansion of the project.** I haven't actually designed the signage, nor have I produced the suggested social media campaign or any of its elements. Open source is a fantastic mechanism for converting a kernel of an idea into massive, tangible results (I'm typing this, like all of my work—and play, for that matter!—on Linux, a truly revolutionary, world-changing piece of open-source software).

In a scenario where I had more time, I would thus open-source this project and address an entire alternative media space in the process. I'm honestly tempted to do so: on a personal digression, I experienced another flat tire going to the grocery store the other night, and my wife and I found ourselves having to engage in the familiar—always inconvenient and uncomfortable—exercise of jacking up my car, removing the wheel, and retrieving and installing my well-used "donut" from the trunk. While I can't directly attribute this to a pothole, I don't doubt that the state of St. Louis's roads contributed to this occurrence; I've never had to replace tires at such a pace (the wide availability of used tire stores in the city speaks to the extent to which this is a shared problem).

Additionally, I would refine my approach a little, in that I would address the general public more thoroughly, and use the results to address municipal authorities in a less-abstruse/statistical manner (while there are certainly some very intelligent, statistically-inclined figures in any large municipal government, trotting out p-values, etc. isn't necessarily the most effective approach for speaking to them at-large).

Finally, I would also include St. Louis County and its services. In the interest of time and to maintain focus, I only incorporated St. Louis City services and data in my analysis and outreach proposal, but there can frequently be confusion as to where the city limits end and the county begins, and these use different points of contact, involve different statistics (though, doubtless, many areas within the county are also underserved and could use the same treatment), and involve different governance. Employing a mechanism whereby the same site could be used to determine a user's location (with the user's permission, of course) to route them automatically to the proper point of contact would greatly increase the site's utility and the project's reach.
