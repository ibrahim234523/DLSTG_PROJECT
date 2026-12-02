# DLSTG Project

Initial PM2.5 forecasting pilot using Pakistani PAQI sensor data, with folders prepared for India PM2.5, ERA5/MERRA-2 weather, and FIRMS crop-fire detections.

## Dataset folders

- `data/pm25/pakistan/`: PAQI PM2.5 time series
- `data/pm25/india/`: India PM2.5 measurements (measurement export still needed)
- `data/pm25/metadata/`: OpenAQ station catalog
- `data/wind/era5/`: ERA5 GRIB file
- `data/wind/merra2/`: optional MERRA-2
- `data/crop_fires/firms/`: FIRMS CSV files
- `data/processed/`: prepared hourly data and baseline results

## Run the initial pilot

1. Install packages listed in `requirements.txt` in your Python/Jupyter environment.
2. Run `01_data_check.ipynb` to review the files.
3. Run `02_data_fusion.ipynb` to create the hourly PAQI table for the Punjab-area bounding box.
4. Run `03_baselines.ipynb` for persistence, rolling-mean, and HistGradientBoosting forecasts at 1, 24, 48, and 72 hours.
5. Use `04_dlstg_model.ipynb` to inspect wind and fire inputs before adding graph features.

The first baseline is Pakistan-only because the current OpenAQ file is station metadata, not PM2.5 measurements. Add the India/Pakistan OpenAQ measurements CSV to `data/pm25/india/` before running a cross-border comparison.

Raw datasets are excluded from Git by `.gitignore`, but the folders remain in the repository.
