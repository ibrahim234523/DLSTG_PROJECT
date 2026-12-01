# Punjab–Delhi Air Quality EDA — executed version 1

## Start here

1. Read `EDA_Findings.md` for the main results and project implications.
2. Open `Integrated_Air_Quality_EDA.html` for the presentation view of the integrated analysis.
3. Open `Forecast_Groups_EDA.html` for seasonality, missingness, spikes and wind-conditioned relationships.
4. The corresponding executed notebooks are in `notebooks/`. Tables and figures are in `results/`.

## Scope

The full OpenAQ archive was scanned: 251,506,094 rows across all parameters. Detailed analysis focuses on PM2.5, with an explicitly provisional geographic box of 27.5–34°N and 69–78°E. The PAQI 2023–2026 CSV, all six FIRMS files, both ERA5 station tables and all three CAMS annual GRIB files were read. Original source data are preserved in the user-supplied Drive collection. Their stable IDs, expected byte sizes and downloaded-file checksums are recorded.

This version contains computed exploratory results, not trained forecasting models. Geographic boundaries, station inclusion criteria, sensor validation and final evaluation thresholds remain explicit research decisions.

## Reproduce

Use Python 3.12. Install dependencies from `requirements.txt`, then run these scripts from the project directory:

```
python download_inputs.py
python profile_openaq.py
python extract_cams.py
python build_checkpoint.py
python run_notebook.py
python run_notebook.py forecast_groups.py
```

The package includes selected processed Parquet files so plots and station-level analysis can be inspected without re-scanning the large archive. Original ERA5 station tables, raw CSV/GRIB sources and the large OpenAQ gzip are recoverable from Drive using `download_inputs.py`; they are excluded from this package to avoid duplicating the original collection.

`run_notebook.py` executes each code cell in a shared Python namespace and records outputs, including figures, in standard notebook format. It uses direct interpreter execution because socket restrictions prevented launching a Jupyter kernel here. The notebooks remain editable and runnable in Jupyter normally. All report outputs were computed, not fabricated.

## Method choices

- UTC alignment; local clock time for diurnal profiles.
- Separate parameter/unit profiles. PM2.5 in µg/m³ only for regional modelling tables.
- Original raw values retained. Negative PM2.5 and values over 10,000 µg/m³ excluded from the working hourly table. This broad upper guard quarantines obvious corruption, not a validated instrument range; counts above 1,000/2,000/10,000 are shown.
- Exact sensor/time/value deduplication; within-sensor hourly averaging, then equal sensor weighting within location-hour.
- Daily means require at least 18 observed hours, an exploratory completeness rule.
- Regional means give equal weight to reporting stations; contributing station counts are shown.
- Fixed-panel sensitivity uses ≥240 qualifying days per year in 2023–2025.
- Wind groups: calm <1 m/s, windy ≥3 m/s; directional alignment within 45° for selected lag comparisons.
- Spike episodes use station-specific full-record daily 95th percentiles for description only. Forecast evaluation must use separately fixed thresholds.
- ERA5 station/time uniqueness checked before joins. CAMS compared at native three-hour timestamps, with kg/m³ converted to µg/m³.
- PAQI is compared with OpenAQ, never blindly concatenated.

## Limitations and extensions

No verified city boundaries were available; country and coordinate-based region groups are supplied. Full source-quality flag reconciliation, long flatline-run validation, instrument-specific high-value screening, deseasonalized directional tests, station-specific upwind fire exposure and original ERA5 precipitation accumulation validation remain extensions. PAQI original ICARTT and ERA5 raw wind ZIPs were not reprocessed; existing derived inputs were used with their transformation scripts understood. No humidity correction was fitted. Fire associations are not causal attribution. Future reanalysis values must not be treated as forecast-origin inputs. Endpoint checks do not imply a complete future trajectory.
