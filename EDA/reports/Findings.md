# Punjab–Delhi air quality: executed EDA

All numerical results below come from this local run. Detailed evidence and code are in the executed notebooks.


## What the collection contains

Which sources provide independent evidence?

The full OpenAQ scan contains 251,506,094 parameter observations, including 25,595,939 PM2.5 readings. PAQI originals and CSVs are overlapping representations. ERA5 station extracts are transformations of gridded reanalysis; CAMS is a modelled regional estimate. Six FIRMS files provide 2023–2025 detection pixels. No separate OGD or MERRA-2 files were supplied, but the two data.gov.in metadata stations have no supplied PM2.5 rows. CPCB and Hawanama are present upstream providers within OpenAQ. Provider names in the registry identify the actual upstream monitoring mix.

Evidence: openaq_parameter_inventory.csv, canonical_station_registry.csv



## Coverage determines study design

Do multi-year filenames establish a dense three-year panel?

The working region contains observed PM2.5 at {'IN': 155, 'PK': 381} stations. Calendar-year options with at least 70% observed hours number {('IN', 2023): 1, ('IN', 2024): 1, ('IN', 2025): 78, ('PK', 2023): 2, ('PK', 2024): 4, ('PK', 2025): 3}. Recommended all-source option: June–November 2025, with 82 Indian and 66 Pakistani stations at ≥70% period completeness. A broader-network pollution/weather option is January–October 2026, with 117 Indian and 105 Pakistani stations at the same threshold, but contemporaneous supplied FIRMS/CAMS are unavailable in 2026. Retain 2023–2024 as sparse descriptive context. The simultaneous-country table quantifies hours with at least five or twenty stations per country. Partial 2026 is excluded from annual panel comparisons. Completeness is measured before imputation.

Evidence: simultaneous_country_hours.csv, candidate_station_year_panels.csv, recommended_station_year_options.csv, candidate_period_panel_comparison.csv, daily_completeness_sensitivity.csv



## Corruption and comparability

Which observations need quarantine, and which differences may reflect equipment?

3,415 PM2.5 observations exceed 10,000 µg/m³ or are nonfinite, across 53 stations. The working guard retains 0–10,000 µg/m³, with 1,000 and 2,000 sensitivity thresholds. These are exploratory screens, not instrument calibration limits. Retained values including 9,999.9 warrant sentinel/saturation investigation and are not certified genuine smog. In the working rectangle, the Indian reading-weighted mean changes from 71.75 to 69.63 µg/m³ when the cap tightens from 10,000 to 1,000; its median remains 48. Pakistani statistics are unchanged by those upper caps. Negative values and high tails are counted separately. Raw values are preserved. Country comparisons remain confounded by provider and monitor type; use country × provider strata rather than attributing differences solely to geography. Averaging first within sensor-hour and then equally across sensors avoids letting faster instruments dominate. Original averaging-window metadata are absent from the measurement CSV, so hourly bins cannot be assumed identical physical averaging windows.

Evidence: quality_by_station_sensor.csv, raw_key_conflicts.csv, threshold_geography_sensitivity.csv, observation_frequency.csv, provider_country_shift.csv, retained_tail_repeated_values.csv, retained_tail_station_context.csv



## Source overlap

Can PAQI simply be appended to OpenAQ?

132 PAQI sites have matched-hour comparisons to OpenAQ candidates. Candidate proximity within 50 m is followed by value and timestamp agreement. The canonical pollution table uses OpenAQ only; PAQI remains a separately analysed source, avoiding double-counting and ambiguous colocated matches. This conservative policy leaves potential PAQI-only complementary periods unused rather than treating them as independent data. Original-to-CSV checks and sentinel counts are recorded in paqi_validation.json.

Evidence: paqi_openaq_candidate_sites.csv, paqi_openaq_agreement.csv, paqi_station_coverage.csv



## Pollution and wind

Which patterns motivate forecast groups?

Daily cycles use country-local time (India UTC+5:30; Pakistan UTC+5). Monthly profiles and seasonal wind strata describe associations across changing station histories. Pooled station-hour means are about 80.5 versus 52.3 µg/m³ for calm versus windy Indian observations, and 104.7 versus 48.3 for Pakistan; these mix seasons, sites and equipment and are not causal contrasts. Exploratory spike episodes exceed each station’s full-record daily 95th percentile; they are EDA labels only. Training-only thresholds must replace them in held-out evaluation. Calm <1 m/s and windy ≥3 m/s are exploratory definitions. Relative humidity associations mix atmospheric effects with possible low-cost sensor response; no correction is fitted.

Evidence: station_month_profiles.csv, station_local_hour_profiles.csv, station_spike_episodes.csv, wind_grouped_pm25.csv, season_wind_groups.csv, wind_threshold_sensitivity.csv, daily_severity_groups.csv, pollution_distribution_groups.csv



## Spatial relationships

Does spatial correlation prove cross-border transport?

Raw versus calendar-month-anomaly pair medians are {'correlation': {False: 0.807, True: 0.684}, 'anomaly_correlation': {False: 0.454, True: 0.211}}. Pairs require ≥100 common qualifying days. Removing monthly station means tests shared seasonality; remaining correlation still cannot establish transport. The wind-conditioned lag table uses at most five cross-border pairs selected by overlap, with receiver-time winds, and is an oracle descriptive diagnostic. Test no-graph, distance, fixed-wind and switching-wind models later; EDA does not establish a winner.

Evidence: station_pair_correlations.csv, spatial_anomaly_sensitivity.csv, wind_conditioned_pair_lags.csv



## Fire and CAMS context

What can external activity and regional reanalysis contribute?

Fire radius/lag features cover a labelled subset of ten highest-coverage stations per country, using nominal/high-confidence vegetation pixels within 50/100/200 km and strictly preceding 1/3/7-day windows. Upwind counts use ERA5 daily flow and a 45° cone; these are descriptive exposure proxies. Across the twenty selected stations, median fire/pollution correlations range from 0.160 (50 km, preceding one day) to 0.249 (200 km, preceding seven days). Shared seasonality and selection prevent attribution of pollution to those detections. Detection absence is not absence of burning. CAMS comparisons use native three-hour UTC matches and kg/m³ × 1e9 conversion. Across stations, country median CAMS bias is {'IN': 145.51, 'PK': 52.05} µg/m³; reanalysis is neither independent ground truth nor an operational forecast.

Evidence: firms_types_confidence.csv, fire_radius_lag_associations_subset.csv, cams_station_comparison.csv, cams_group_comparison.csv



## Forecast readiness

Which observations are actually eligible at an origin?

Readiness tables distinguish endpoint availability from 24 complete history hours plus every future hour through 24/48/72 h. For the all-source June–November 2025 panel, train June–August, validate September and test October–November. For 2026, train January–July, validate August–September and test October–20 November. All target endpoints stay within split boundaries. The 2025 six-month option cannot establish multi-year generalization. Pakistani rows remain country holdouts in India-only training. The exported table shows provider-specific counts and target distributions. Refit all thresholds and transformations using training observations only. Historical pollution availability assumes reporting latency that is not supplied. Future ERA5, EAC4 and future fire detections must never silently enter a realistic forecast; oracle-weather experiments need separate labels. Integrated feature tables preserve pollution rows with explicit weather masks and pass a no-row-multiplication assertion.

Evidence: forecast_trajectory_readiness.csv, chronological_2025_allsource_option.csv, chronological_2026_crossborder_option.csv, observation_loss_funnel.csv, weather_join_rates.csv, weather_quality.csv



## Decisions and remaining scientific limits

What is defensible now?

Use the supplied study rectangle as an exploratory scope, with the exported narrow/broad sensitivity. Use the June–November 2025 panel for all-source analyses or the broader 2026 pollution/weather panel; do not claim three dense cross-border years. Keep an India-only training and Pakistan station holdout experiment separate from mixed-country training; compare provider and equipment strata. Use station-specific availability masks and never fill long gaps to manufacture continuity. City summaries use only explicit supplied locality names such as Lahore and Islamabad; these are metadata-reported labels, not boundary-verified subregions. Other stations remain unlabelled. Original ERA5 wind checks are representative first-message checks, not exhaustive certification. Original extra-weather grids were not supplied; precipitation accumulation semantics remain unresolved, so rainfall totals are not interpreted. Sensor calibration, physical airshed boundaries, delivery latencies and provider-equipment confounding remain limitations. No forecasting model has been trained.

Evidence: era5_original_validation.csv, regional_gap_flatline_flags.csv, explicit_city_groups.csv, proposal_provider_presence.csv
