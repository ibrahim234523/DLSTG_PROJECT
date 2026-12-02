"""Resolve supplied archives consistently for preparation and source checks."""
from pathlib import Path
import glob
import json
import os

ROOT = Path(__file__).resolve().parents[2]


def input_archives():
    config = json.loads((ROOT / "config/analysis.json").read_text())
    pattern = os.path.expandvars(os.path.expanduser(
        os.environ.get("AQ_ARCHIVE_GLOB", config["archive_glob"])
    ))
    if not Path(pattern).is_absolute():
        pattern = str(ROOT / pattern)
    archives = sorted(Path(path) for path in glob.glob(pattern) if Path(path).is_file())
    if not archives:
        raise FileNotFoundError(
            f"No input archives match {pattern!r}. Set AQ_ARCHIVE_GLOB to the "
            "supplied aq_datasets*.zip files; see EDA/README.md."
        )
    return archives
