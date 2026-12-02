# Punjab–Delhi air-quality EDA

This directory is self-contained within the shared repository. The existing project notebooks at `../notebooks/` are separate from the executed EDA notebooks here.

The original handoff remains unchanged in `Air_Quality_EDA_Local_Handoff/` as historical context; its older findings and runner instructions are superseded by this README and the current `reports/`.
The included outputs were computed from five supplied `aq_datasets*.zip` archives. Raw and derived datasets are excluded from Git. Obtain those same archives from the project owner and retain their original filenames. By default, scripts look in `~/Downloads`; set `AQ_ARCHIVE_GLOB` for another location. Selected members are preserved byte-for-byte in `data/raw/`. Annual ERA5 nested archives are read temporarily rather than permanently expanded. Existing input checksums are in `outputs/manifests/input_hashes.json`; the historical archive inventory records the original run location.

## Reproduce

From the repository root, enter `EDA/` first. The source run used Python 3.14.7 on macOS ARM64; the portable requirements are validated below with a fresh Python 3.14 environment. The environment needs native ecCodes libraries, supplied by the pinned `eccodeslib`/`eckitlib` wheels on supported platforms.

Create the environment and install dependencies:

```sh
cd EDA
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r requirements.txt
# Optional: override the default ~/Downloads/aq_datasets*.zip input location.
export AQ_ARCHIVE_GLOB='/path/to/archives/aq_datasets*.zip'
./reproduce.sh
```

`requirements.txt` pins the executed package versions using installable package names. The original machine-specific dependency listing is retained only as provenance in `outputs/manifests/original_requirements.txt`. `config/analysis.json` documents the study choices; scripts currently implement the documented constants explicitly, so change the corresponding SQL constants when conducting further variants. `prepare.py` accepts the actual supplied filenames without renaming originals. Both archive-reading stages use `AQ_ARCHIVE_GLOB`, falling back to `archive_glob` in `config/analysis.json`. Relative patterns resolve from this EDA directory. Missing archives fail with an actionable error. Notebook execution uses nbclient with a real Jupyter kernel and preserves error output on failure.

After installing dependencies, `./reproduce.sh` runs all stages in order and selects its own working directory. Full reproduction processes hundreds of millions of observations and requires several GB of local storage; it is not a quick notebook run. The pipeline creates processed Parquet files before executing the notebooks. Launch notebooks with this `.venv` as the kernel and `EDA/` as the working directory (or use the runner). Raw preparation and CAMS extraction reuse existing complete files; full OpenAQ profiling and notebooks rerun.

## Reading path

- `reports/Air_Quality_EDA.html`: self-contained presentation report.
- `reports/Findings.md`: evidence-linked findings and limitations.
- `notebooks/coverage.ipynb`, `integrated_analysis.ipynb`, `forecast_groups.ipynb`, `extended.ipynb`: executed explanations and full code.
- `reports/Data_Dictionary.md`: source meanings, units, keys and transformation policy.
- `outputs/tables/`: full machine-readable summaries (report tables show previews).
- `outputs/figures/`: exported PNG figures.
- `outputs/manifests/`: archive members, actual SHA-256 hashes, original PAQI header, schemas, validation and logs.
- `data/openaq_pm25.parquet`: full PM2.5 readings retaining raw values.
- `data/regional_hourly_pm25.parquet`: screened station-hour observations.
- `data/integrated_retrospective.parquet`: left-joined retrospective weather with availability masks.
- `data/fire_exposure_subset.parquet`: explicitly labelled 20-station fire radius/lag exploration.

No imputation and no forecasting model training. OpenAQ is the canonical pollution source; PAQI is separately analysed and reconciled, never independently appended. Derived data are gitignored. The `results` symlink supports refactored starter code and points to `outputs/tables`.

## Processing and limitations

Datetime offsets are converted to UTC before hourly truncation. Country-local hour profiles use UTC+5 and UTC+5:30. Upstream averaging-window metadata are absent; resampling does not make instruments identical. Exact sensor/time/value duplicates are collapsed, sensor-hour readings averaged, then sensors weighted equally within station-hour. Conflicts remain documented. Pollution guard 0–10,000 µg/m³ quarantines numerical corruption; stricter thresholds and geographic/completeness variants are exported. Daily means require ≥18 observed hours, with 12/24-hour sensitivities.

ERA5 is nearest-grid reanalysis, CAMS is native three-hour modelled concentration. Rain accumulation semantics are unresolved and rain totals are not interpreted. Future reanalysis is unavailable to realistic forecasts; wind-conditioned receiver-time analyses are retrospective diagnostics. FIRMS detections are neither unique fires nor causal evidence of crop burning. City labels are not guessed from coordinates. Source registry provider and equipment strata are essential to interpreting country differences.

## Repository contribution and provenance

Commit source, configuration, executed notebooks, reports, summary tables, and figures.
Keep raw/processed `data/`, `.venv/`, caches, databases, and runtime logs local; the
scoped `.gitignore` enforces this. The relative `results` symlink is retained for
analysis code that writes to `outputs/tables`. Do not replace it with a second
copy of the output directory.

`outputs/manifests/run_manifest.json` and the executed notebooks describe the
original analysis run. Their source hashes predate the migration's archive-path
and dependency portability edits; they are retained as historical evidence,
not presented as a fresh full execution. See [migration validation](MIGRATION.md)
for the checks performed in the shared repository.
