#!/bin/sh
set -eu
cd "$(dirname "$0")"
.venv/bin/python src/aq_eda/prepare.py
.venv/bin/python src/aq_eda/profile_stream.py
.venv/bin/python src/aq_eda/extract_cams.py
.venv/bin/python src/aq_eda/source_checks.py
.venv/bin/python src/aq_eda/run.py coverage integrated_analysis forecast_groups extended grid_checks study_options tail_review
.venv/bin/python src/aq_eda/report.py
