# Shared-repository migration

The EDA project was copied into `EDA/` from the local `DL STG EDA` workspace
on 1 December 2026. The original workspace and the shared repository's existing
modelling notebooks were preserved. Raw and derived datasets were copied locally
into ignored `EDA/data/`; they are not included in the Git commit or pull request.

## Changes

- Added the source, configuration, executed notebooks, reports, figures, summary
  tables, and original handoff under one EDA directory.
- Replaced hardcoded user paths with `AQ_ARCHIVE_GLOB` and a configurable default
  of `~/Downloads/aq_datasets*.zip`, shared by both archive-reading scripts.
- Added an explicit missing-archive error and skipped ZIP directory entries.
- Replaced local wheel URLs with package version pins. Retained the original
  environment listing in `outputs/manifests/original_requirements.txt` as history.
- Added scoped ignore rules, a repository README entry, and GitHub attributes to
  collapse generated outputs in reviews. Retained the relative `results` symlink.
- Removed trailing whitespace from a few generated HTML lines and the findings
  EOF. Updated the report writer to emit a single final newline in the findings.

## Validation

- Installed all 70 pinned packages into a fresh Python 3.14.7 virtual environment
  using the portable requirements with cached packages and local wheel sources.
  An earlier Python 3.12 resolution succeeded, but its slow downloads were
  cancelled; Python 3.12 runtime compatibility is not claimed.

- In that fresh environment, checked dependency consistency, scientific-library
  imports, a real Jupyter kernel, and a 3,371,439-row Parquet read; then reran
  preparation, source checks, full input hashing, and report generation successfully.
- Compared 187 copied artifacts with the originals before portability edits;
  all matched byte for byte. Subsequent generated-text edits only normalize whitespace.
- Parsed all current Python source and verified shell syntax.
- Checked all seven current notebooks: every code cell has an execution count,
  with no stored error outputs. These are preserved original executions.
- Exercised default, absolute, relative, and missing archive patterns.
- Ran preparation, native ERA5 source checks, full extracted-input hashing, and
  report generation from the relocated project using the existing Python 3.14.7
  environment. Input hashes, ERA5 results, HTML report, and findings agree with
  the original workspace (ignoring final whitespace).
- Checked data and results symlinks, ignore rules, staged file sizes, and common
  credential patterns. The largest included file is approximately 6.2 MB.

The historical `run_manifest.json` describes the original analysis execution;
its source hashes predate portability edits. This migration does not claim a new
full scan of the 251-million-row OpenAQ source or a full execution of all notebooks.
Validation results specific to this migration are recorded separately in
`outputs/manifests/migration_validation.json`.
