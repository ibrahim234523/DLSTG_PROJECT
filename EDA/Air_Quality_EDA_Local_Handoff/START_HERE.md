# Local Codex handoff: Punjab–Delhi air-quality EDA

## What to give Codex

1. Extract this ZIP into a repository or a new working directory.
2. Put the original data ZIP/folders beside it or inside the repository. Do not rename or overwrite originals just to fit the supplied scripts.
3. Open that repository with local Codex.
4. Copy the text from `CODEX_PROMPT.md` into Codex. If your data are elsewhere, add their absolute path.

Codex should first inspect the repository and available inputs, propose its working layout in a short progress message, organize reusable code and notebooks, then execute the plan. It should proceed through routine choices without asking for approval at every stage.

## What this package contains

- `EDA_PLAN.md`: full scope, research questions, grouping, workflow, quality rules and acceptance criteria.
- `CODEX_PROMPT.md`: ready-to-paste execution instruction.
- `proposal/Project_Proposal.md`: transcription of the proposal read from the current Google Doc.
- `starter_project/`: existing analysis scripts, three executed notebooks, HTML views, figures and CSV results. These are a starting implementation to review, not a finished approved research result.
- `starter_project/source_manifest.json`: original Drive IDs, expected sizes and downloaded-file hashes.
- `starter_project/requirements.txt`: versions used for the existing run, not a requirement to downgrade a working local environment.

Raw datasets and processed Parquet files are excluded from this handoff ZIP. Supply the original data collection separately. Local Codex should regenerate processed tables and may reuse existing outputs only after checking provenance.

## Important status

Work was stopped at the user's request before further analysis and final editorial review. Full OpenAQ profiling and integrated exploratory notebooks did run. A download workaround resolved the earlier 256 MB transfer limit; this is no longer a reason to split files. The supplied public-Drive download helper is optional when local inputs already exist.

The notebook runner used direct Python cell execution because this environment could not launch a socket-based Jupyter kernel. Local Codex should normally execute notebooks using Jupyter/nbclient locally, fixing environment issues rather than silently fabricating outputs.

## Useful first results to verify

- Full OpenAQ archive: 251,506,094 rows across parameters; 25,595,939 PM2.5 rows.
- Regional working hourly PM2.5 table: 155 Indian and 381 Pakistani locations under the current exploratory box and screening rules.
- Severe invalid OpenAQ values exist. The sampled audit missed them.
- Only two stations meet the exploratory ≥240 qualifying days/year rule in all of 2023–2025. Do not present three dense years of cross-border coverage as established.
- PAQI/OpenAQ candidate matches and agreement must be reconciled before combining sources.
- ERA5 joins cover almost all retained regional observation hours, but source-key and timestamp validation must remain in the pipeline.

Read `EDA_PLAN.md` before deciding whether to retain these choices.
