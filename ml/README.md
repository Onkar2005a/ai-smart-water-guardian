# AI Smart Water Guardian — ML and data preparation

This module owns dataset intake, source-specific preprocessing, exploratory data analysis, evaluation design, and (in a later approved milestone) reproducible model training. Online inference remains behind the backend prediction service in the shared contract. Milestone 6 adds offline exploratory trained models; online deployment remains unapproved.

## Environment

Use the workspace Python 3.12 virtual environment on Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r ml\requirements.txt
```

`requirements.lock.txt` records the exact resolved dependency closure from the development environment. The portable requirements file holds compatible major-version ranges; when creating another environment, use the lock where platform compatibility allows.

## Acquired data and reproducible EDA

Read [DATASETS.md](DATASETS.md), [DATA_DICTIONARY.md](DATA_DICTIONARY.md), and [FEASIBILITY_REPORT.md](FEASIBILITY_REPORT.md) before using the source extracts. The two NWIC CSVs in `data/raw/` are intentionally excluded from Git pending license-term review. Their portal URLs, source metadata, checksums, dimensions, units, and limitations are documented.

Preprocess each source independently and regenerate reports/charts:

```powershell
.\.venv\Scripts\python.exe -m ml.src.preprocess
.\.venv\Scripts\python.exe -m ml.src.eda
.\.venv\Scripts\python.exe -m pytest ml\tests -q
```

The processed extracts preserve source columns and provenance, add canonical direct-match feature columns, retain missing values as null, and flag exact duplicate rows without silently removing them. Broad pH/nonnegative concentration screens flag values without excluding them. Conductivity is not converted to TDS; total solids are not treated as TDS; the two publishers' records are never joined as if they came from the same sample.

The notebook `notebooks/01_public_dataset_eda.ipynb` calls the same source code and displays the generated tables and figures. EDA outputs are under `reports/eda/`.

## Directory policy

- `data/raw/`: original sourced CSVs, ignored by Git, preserved locally without edits.
- `data/processed/`: generated source-specific extracts, ignored by Git.
- `notebooks/`: reviewed, reproducible analysis notebooks; no embedded secrets or unlicensed raw data.
- `src/`: deterministic preprocessing and EDA code.
- `models/`: future approved model artifacts; ignored by Git.
- `reports/`: compact, reviewable EDA summaries and figures.
- `config/`: versioned evaluation configuration only; no credentials.
- `tests/`: parser/preprocessing integrity tests. Inline fixtures are clearly synthetic test fixtures, not experimental records.

Do not commit credentials, raw bulk data, trained artifacts, or synthetic observations presented as measured data. Model training is out of scope until the dataset, task label/horizon, rights, grouping, and validation design are approved.

## Milestone 6 training and local inference

Read `reports/training/TRAINING_REPORT.md` and `DATASET_RESEARCH.md` before running. Source reuse scope is unresolved; artifacts remain local, excluded from Git, and restricted to educational exploratory review. No model is registered with the API.

```powershell
.\.venv\Scripts\python.exe -m ml.src.train
.\.venv\Scripts\python.exe -m pytest ml/tests -q
.\.venv\Scripts\python.exe -m ml.src.infer MODEL INPUT.json --acknowledge-experimental
```

`notebooks/02_exploratory_training.ipynb` reproduces training and plots. The inference script accepts history JSON (`station`, `records` containing source `timestamp` and `value`) for forecast models, or direct pH/TDS fields for anomaly models. All outputs are experimental. Source timestamps have undeclared timezone and are kept naive. Complete latest three samples are required; preserve earlier missing records for training-consistent expanding means.

Nine actual pipelines plus adjacent metadata/checksums are saved in `models/exploratory/`. Neither the pH validation-selected Random Forest nor TDS learned models beat the relevant baselines on final MAE. See measured results and chronological CV. Classification stays blocked and no anomaly detection accuracy is claimed.
