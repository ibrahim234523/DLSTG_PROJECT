# Preliminary findings from the executed starting notebooks

These are computed starting results awaiting local scientific and editorial review. See the EDA plan before choosing final thresholds or study periods.

- The OpenAQ archive contains 251,506,094 rows across parameters, including 25,595,939 PM2.5 records. Multiple units and parameter types must remain separate.
- Some raw values are plainly corrupt. Indian PM2.5 includes negative values and a maximum around 7.69e15 µg/m³; 3,415 Indian readings exceed the exploratory 10,000 µg/m³ guard. Final quality rules need source/instrument review and sensitivity analysis.
- In the provisional region, the screened hourly table contains 155 Indian and 381 Pakistani locations. These are not counts of continuously usable reference stations.
- The OpenAQ metadata inventory is strongly imbalanced by monitor type: 643 Indian and 5 Pakistani locations have is_monitor=True across the complete inventory. Actual PM2.5 availability must be evaluated separately.
- Only two regional locations meet ≥240 qualifying days in each year of 2023–2025 under the current rule (qualifying day: ≥18 observed hours). The plots show that broad simultaneous coverage is much stronger later, so a three-year dense panel is not established.
- ERA5 station tables have no duplicate station/time groups in the run, and weather joins match over 99.99% of retained regional hourly observations. They are reanalysis grid estimates rather than independent station weather instruments.
- PAQI and OpenAQ overlap materially. Candidate matching within 50 m found 195 PAQI site IDs; agreement differs among candidate pairs. Do not treat matches as a final unique station mapping or concatenate sources.
- CAMS comparisons show substantial positive biases for many stations at matched timestamps. Investigate seasonal, location and monitor-type effects before using it as a feature or baseline.
- Simple regional fire-count associations are weak and do not demonstrate an absence or presence of a causal fire contribution. Station-specific proximity/upwind features and seasonal controls are a next step.

The most important project decision is station/period selection based on joint coverage, source quality and cross-border comparability. The executed notebooks and exported tables provide evidence for that decision; they do not resolve it automatically.
