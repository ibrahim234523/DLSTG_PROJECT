# Complete EDA execution plan

## 1. Purpose and deliverable

Create an explanatory, reproducible, presentation-ready account of the finalized air-quality collection. The project forecasts PM2.5 across the Punjab–Delhi airshed at 24, 48 and 72 hours; compares no-graph, distance, fixed-wind and switching wind/calm relationships; examines smog spikes and missing stations; and evaluates transfer from Indian to Pakistani locations, including Lahore where feasible.

The EDA must establish what data exist, where and when they are usable, their quality and comparability, their observed patterns, the relationships motivating features/graphs, and the feasibility of the proposed experiments. It must not assume the modelling hypothesis is true.

Produce one coherent narrative spanning all sources, with separate source checks underneath. Compute coverage and quality summaries on full relevant inputs; use labelled samples only where plots or computationally expensive exploratory comparisons need them.

## 2. Inspect and organize the repository

Before processing, inspect existing instructions, source ZIPs, folders, manifests, scripts and environment. Locate inputs by their actual contents and schemas. Do not assume a fixed nesting structure or move originals destructively. If unpacking, retain original archives and record extracted paths. Check free disk/RAM; stream the OpenAQ gzip rather than materializing its roughly 29 GB expanded CSV unnecessarily.

A suggested layout, adaptable to the repository:

```
config/                  paths, geographic scope, quality thresholds
src/aq_eda/              ingestion, validation, harmonization, features, plots
notebooks/               explanatory executed notebooks
reports/                 final HTML and Markdown
outputs/tables/          CSV/Parquet summaries
outputs/figures/         publication-quality PNG/SVG
outputs/manifests/       provenance, hashes, run status and environment
 data/raw/               unchanged supplied sources, normally gitignored
 data/interim/           parsed and standardized data
 data/processed/         canonical tables and feature tables
```

Use configuration/relative paths, deterministic seeds and resumable stages. Keep large data and caches out of Git. Preserve user work. A clean final notebook may be a unified notebook or an ordered set of notebooks with a clear index; choose whichever remains understandable and practical locally.

## 3. Available source families and lineage

| Family | Files known from the Drive collection | Interpretation |
|---|---|---|
| OpenAQ | `openaq_in_pk_stations.csv`, `openaq_in_pk_2023_2026.csv.gz`, checkpoint TXT | Aggregated upstream monitoring networks; station metadata and long-format parameter measurements |
| PAQI/NASA | Original ICARTT `.ict`, `paqi_all_data.csv`, `paqi_2023_2026.csv` | Same underlying Pakistani sensor observations in original, reshaped and date-filtered forms |
| ERA5 | Annual wind ZIP/GRIBs; `era5_station_winds.parquet`; `era5_station_extra.parquet` | Gridded reanalysis plus nearest-cell extraction at OpenAQ locations |
| FIRMS | Six `viirs-snpp_YEAR_COUNTRY.csv` files for 2023–2025 and India/Pakistan | Satellite detection pixels, including different hotspot types |
| CAMS EAC4 | `cams_eac4_2023.grib` through 2025 | Modelled/reanalysed PM2.5, PM10 and total aerosol optical depth |
| Documentation | Audit and preparation scripts | Background provenance and transformation definitions |

The proposal names CPCB, Hawanama, OGD and MERRA-2 as well. CPCB/Hawanama may already be upstream providers within OpenAQ. Separate OGD and MERRA-2 inputs were not observed in the inspected folder: discover whether the supplied local collection includes them, otherwise mark unavailable. Never invent a missing source or count a provider and its redistribution as independent observations.

Record actual filenames, size/hash, schema, units, coordinate system, geometry, timestamp interpretation, frequency, actual coverage, quality flags and processing lineage. Read original PAQI header metadata and relevant ERA5 GRIB metadata where available. Consult the acquisition scripts and compare representative original-to-derived values. Treat the old audit as evidence to verify, not an authoritative replacement for current computation.

## 4. Data understanding and inventory

Define the unit of observation for every table: sensor reading, station-hour, grid-hour or satellite detection. Present a concise source dictionary with plain-language meanings. Distinguish measured pollution from reanalysis and explain why supporting sources matter for the proposal.

Profile every parameter/unit combination in OpenAQ; do not pool gases, temperature, humidity and particulates. Detailed pollutant analysis prioritizes PM2.5. Summarize metadata inventory separately from stations with actual PM2.5 readings. A station's metadata start/end dates do not prove continuous PM2.5 coverage.

Reconcile file rows and date ranges, including UTC conversion across calendar boundaries: local January 1 can become December 31 UTC. Partial 2026 must not be compared as a full calendar year.

## 5. Geography, time and station selection

Show downloaded coverage before selecting the study region. The existing working box is latitude 27.5–34°N, longitude 69–78°E; it includes Delhi but is not a validated airshed boundary. Explain and, if justified, refine it. Keep potentially relevant surrounding fire/weather context; pollutant station selection and fire influence domain need not be identical.

Map all stations and selected stations by country, provider and monitor type. Where verified geography is available, assign city/subregion groups; record the boundary/geocoding source. Do not infer city labels from a mostly empty locality field or undocumented clustering. Numerical spatial clusters may be supplemental, explicitly labelled as such.

Build station-by-month completeness, active station counts, first/last observations, simultaneous-country coverage and usable stations under multiple completeness criteria. Compare candidate periods and station-panel tradeoffs. A three-year file overlap is not proof of three years of dense overlapping measurements. Recommend a defensible period/panel after examining actual evidence; retain a broader descriptive scope if useful.

Required figures: full/selected station map, coverage heatmap, active stations over time. Required tables: station inventory, station quality/coverage, candidate period/panel comparison and reasons for exclusion.

## 6. Quality checks before cleaning

Check parse failures, missing cells, invalid coordinates, changing location coordinates, invalid units, duplicate keys, conflicting readings, sensor changes, negative values, zeros, extreme values, impossible weather values, repeated identical runs, abrupt jumps and outages. Distinguish row duplication from multiple legitimate sensors. Quantify uncertainty and exclusions by source/provider/country/station.

Calculate missing expected hours and gap lengths, not merely null percentages. Show missingness before imputation. Do not interpolate long outages to fabricate continuity. Flag suspicious readings and keep original values and a quality decision log.

The existing working PM2.5 guard is 0–10,000 µg/m³, adopted to quarantine obvious machine-scale errors. It is not a final sensor-validity range. Review source flags and instruments, characterize tails and run sensitivity comparisons; justify any final thresholds. Report affected counts/stations and changes in conclusions. Retain genuine smog extremes where credible.

For PAQI, reconcile missing-value codes -9999/-7777/-8888 and any source quality tiers; the CSV conversion removed these values and may have skipped malformed rows. Do not equate NASA redistribution/harmonization with reference-grade calibration. Do not fit a humidity correction without suitable reference data and validation.

## 7. Harmonization and overlap

Standardize names, identifiers, units and coordinate handling while preserving source fields. Normalize alignment timestamps to timezone-aware UTC. Document observation averaging-window conventions and hourly resampling. Use country-local time for human daily cycles.

Build a canonical station registry and retain sensor/provider identity. Match PAQI/OpenAQ by candidate proximity plus metadata and timestamp/value agreement. Allow ambiguous/multiple colocated candidates. Show match distances, overlapping periods, agreement and disagreements. Do not append both as independent readings; define a justified source-priority or explicit complementary-coverage policy and retain provenance.

Validate derived ERA5 station tables against a selected set of original grid values where originals exist. Record nearest grid-cell coordinates and distance: nearby stations may share a cell. Check unique station/time keys and avoid join row multiplication. Temperature and precipitation conversions and relative humidity derivation must be documented. Verify precipitation accumulation/reset semantics before interpreting hourly/daily rainfall totals.

CAMS PM mass concentration requires kg/m³ × 1e9 to obtain µg/m³. Aerosol optical depth is dimensionless and describes the atmospheric column; it is not surface PM2.5. Retain three-hour native timing or explicitly document aggregation/interpolation; interpolation does not create independent observations.

FIRMS acquisition date/time is UTC; preserve leading zeros in HHMM. Distinguish vegetation, static land, volcano and offshore classes, and nominal/high/low confidence. Missing years are unknown, not zero burning. Detection pixels are not distinct fires, burned area, emissions or confirmed crop burning.

## 8. Descriptive pollution EDA and grouping

Apply groups purposefully, with counts and coverage visible:

| Group | Questions |
|---|---|
| Station | Distribution, continuity, reliability, local temporal behaviour |
| City/subregion | Spatial differences with verified geographic labels |
| Country | Distribution/coverage shift relevant to transfer |
| Provider/monitor type | Measurement-system differences and possible confounding |
| Local hour/day/month/year | Daily cycles, seasonal patterns, interannual variation |
| Defined seasons/smog periods | Typical versus smog-season behaviour |
| Severity/episodes | Spike intensity, duration, frequency and geographic synchrony |
| Wind speed/direction | Calm/windy and directional associations |
| Fire intensity/proximity/lag | Potential external activity relationships |
| Station pairs/distance | Spatial dependence and graph motivation |

Show PM2.5 quantiles and tail distributions, annual/monthly/diurnal profiles, daily time series with station counts, station comparisons, spatial maps and episode examples. Contrast available-network averages with fixed-panel sensitivity. State averaging weights: high-frequency sites must not dominate regional summaries unintentionally. Show at least one useful country × provider/monitor and season × wind comparison when sample sizes permit; avoid an unreadable all-dimensions cross product.

Use explicit severity definitions and averaging periods. A daily guideline/category must not be applied casually to hourly readings. Full-record station percentiles can describe EDA episodes but must not define test criteria using future information. Compare similar stations/seasons where feasible.

## 9. Weather, wind and station relationships

Inspect weather distributions and coverage independently. Examine PM2.5 against wind speed/direction, relative humidity, temperature, boundary-layer height and verified rain features. Use binned statistics/hexbin plots with counts and stratify by season, country, station or monitor type where confounding matters. Distinguish possible sensor humidity response from atmospheric relationships.

Report station-pair common observation counts with correlations. Examine correlation against distance and selected same-country/cross-border lag relationships. Compare calm/windy and flow-aligned cases; show vector conventions and directional definitions. Inspect deseasonalized/anomaly relationships as a sensitivity analysis. Common seasonality and overlapping network sources must not be mistaken for transport evidence.

Motivate the proposal's no-graph/distance/fixed-wind/switching-wind comparisons without asserting that a dynamic graph will win. Document exploratory threshold and pair selection. Avoid causal cross-border attribution from correlation or a few selected examples.

## 10. Fire and CAMS relationships

Summarize fire detections by country/year/month, confidence/type and selected region. Plot location and seasonality. Inspect regional timelines alongside pollution, then construct station-specific nearby activity across documented radii and preceding time windows. Where practical, add simple upwind alignment using consistent wind conventions; this is an exposure proxy, not a dispersion or causal attribution model. Include lag/radius sensitivity and differentiate no detections from unavailable observations.

Compare CAMS with station measurements at compatible locations/times: paired coverage, bias, MAE, distributions, station/provider/season differences and temporal association. It is regional context or a candidate baseline/feature, not independent ground truth. Report spatial and temporal resolution limitations.

## 11. Integrated data and forecasting feasibility

Create canonical station-hour pollution and supporting feature tables with source flags, observation counts and missingness masks. Retain source tables. Prefer joins that preserve pollutant observations, report join rates and prove no unintended row multiplication. Export data dictionaries and provenance.

For each candidate panel/period, count eligible forecast origins with defined history lengths and targets at 24/48/72 hours. Distinguish endpoint availability from a fully observed future output sequence. Inspect chronological train/validation/test options and cross-border station holdouts; quantify country/provider imbalance and target distribution shift. Do not use a random row split as the primary time-series protocol.

Separate retrospective explanation from information available at forecast origin. Future ERA5/CAMS reanalysis or future fire observations cannot be treated as operational forecast inputs. If the proposal uses an oracle-weather experiment, label it explicitly and separate it from realistic forecasting. Do not train all proposed models as part of this EDA task.

## 12. Presentation

Each substantive section should follow: question → short explanation → evidence/plot → interpretation → implication. Captions specify region, dates, units, sample, aggregation, exclusions and material limitations. Use coherent colours, legible axes and limited panel density. Long inventories and exhaustive statistics belong in exported tables/appendices, not the opening narrative.

A recommended report flow: project/data overview; actual spatial/temporal coverage; quality/comparability; observed pollution; weather and spatial relationships; fire/CAMS; integration and forecast readiness; findings and decisions. Provide a concise executive reading path with the most useful figures and a fuller reproducible notebook path.

Each key conclusion must cite the generated table/figure underpinning it. Include informative limitations, not generic disclaimers. No chart titles or prose should imply unrun experiments or established causation.

## 13. Deliverables and acceptance criteria

- Organized repository with documented input locations and a single documented run path.
- Full input manifest, source dictionary, environment/dependency information, transformation and quality decisions.
- Clean executed notebooks with actual outputs and no execution-error cells.
- Presentation-ready self-contained HTML report plus Markdown findings and a concise project-specific recommendation.
- High-resolution figures and machine-readable tables.
- Reusable processed tables with schema/provenance, reproducible from originals.
- Explicit station/period options supported by coverage evidence, overlap policy and proposed evaluation groups.
- Reconciled row counts, key uniqueness, unit/time checks, join cardinalities and sensible output validation.
- Clear accounting of unavailable data, unresolved scientific choices and any analysis that could not be completed.

Review every final figure and interpretation after execution. Fix errors and stale outputs; do not submit placeholder charts, synthetic substitutes, unrun notebooks or fabricated numerical summaries. Check that raw corruption does not dominate plotted means and that sparse coverage is not obscured by smooth lines. At completion, report completed scope and remaining decisions accurately.
