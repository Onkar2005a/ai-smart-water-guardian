# Milestone 6 training and evaluation report

Nine actual fitted scikit-learn pipelines are stored locally under `ml/models/exploratory/`: three regressors for each of pH and TDS, plus three unsupervised novelty detectors. No deployment-approved model is selected. Backend predictions stay `model_unavailable` until a separately approved integration.

## Data and rights

CWC Andhra Pradesh manual chemistry: 1,434 source rows, 22 stations, 2021–April 2025. Source checksum and URLs are in the run manifest and M5 cards. Only direct measured pH and TDS are used. No external candidate dataset is merged. Reuse scope remains unresolved beyond the portal Other (Open) metadata: artifacts remain local, Git-ignored, and restricted to educational exploratory review. See [additional research and rights decision](DATASET_RESEARCH.md).

Supervised classification remains blocked. The new Zenodo candidate supplies derived aquaculture scoring classes; those are not independent reference labels and do not validate drinking-water safety. The six proposed classifiers (Logistic Regression, Decision Tree, Random Forest, SVM, Gradient Boosting and KNN) are therefore not fitted; accuracy, precision, recall, F1, confusion matrices, ROC-AUC and classification CV are not applicable. No threshold-based demonstration was substituted.

## Forecast design

The origin is the current recorded sample; predict the next observation at the same station. Actual time-to-next-sample is unknown at inference and is not a feature. Results are next-observation forecasts, not a fixed ten-day or minute-level forecast. The final test horizons range from approximately 15 minutes to 290 days (median about ten days); see per-target statistics in the manifest and station intervals in `station_sampling.csv`. Missing source observations are counted; no interpolation or missing-day fabrication is performed. Unknown missed visits cannot be counted without a monitoring schedule.

Train on target times before 2023; validate on origins in 2023 with targets before 2024; test on origins from 2024 onward. Exclude pairs straddling split boundaries. Expanding calendar folds for 2022 and 2023 are in `chronological_cv.csv`. Models remain fitted on training only; no test-driven hyperparameter tuning or refit. Test inputs may use earlier observed test samples in a rolling one-step setting, never unseen future values. All final test stations occur in training; unseen-site transfer is not evaluated.

Features: current raw measurement, previous two consecutive source values, current-inclusive three-sample rolling mean and sample standard deviation, backward rate/day, expanding same-station mean, and origin-month sine/cosine. No future windows, target values, target timestamp or elapsed forecast horizon enters the inputs. Scaling fits training only. Missing consecutive history causes exclusion rather than imputation. No outlier removal; low but source-reported pH values remain, so source-quality concerns affect results. Feature ablation compares raw/current, lags, and the complete set with Linear Regression on validation only; see manifest.

## Actual final holdout results

| Target | Algorithm | N | MAE | RMSE | R² |
| --- | --- | ---: | ---: | ---: | ---: |
| feature_ph | persistence | 215 | 0.223674 | 0.308885 | -0.059107 |
| feature_ph | moving_average | 215 | 0.222589 | 0.294407 | 0.037851 |
| feature_ph | linear_regression | 215 | 0.227304 | 0.308121 | -0.053875 |
| feature_ph | random_forest | 215 | 0.244314 | 0.324639 | -0.169900 |
| feature_ph | gradient_boosting | 215 | 0.238459 | 0.328735 | -0.199606 |
| feature_tds_mg_l | persistence | 207 | 93.850242 | 251.132594 | 0.342801 |
| feature_tds_mg_l | moving_average | 207 | 114.000000 | 296.074600 | 0.086532 |
| feature_tds_mg_l | linear_regression | 207 | 98.598960 | 242.101033 | 0.389221 |
| feature_tds_mg_l | random_forest | 207 | 102.344814 | 268.049314 | 0.251278 |
| feature_tds_mg_l | gradient_boosting | 207 | 101.235676 | 262.919116 | 0.279664 |

pH errors are in pH units; TDS errors are mg/L. Metrics are pooled by sample, so stations with more samples receive more weight. Station-level metrics are provided in `station_test_metrics.csv`; small station counts and unequal coverage limit conclusions. No uncertainty intervals are claimed.

Validation MAE selected Random Forest for pH (0.195843 versus moving average 0.199024), but its final MAE 0.244314 is worse than persistence 0.223674 and moving average 0.222589. Thus the apparent validation gain did not generalize; no pH learned model is recommended for deployment. TDS validation selected persistence (72.303840); all learned models have worse final MAE. Linear Regression has lower test RMSE than persistence for TDS, but the predeclared selection criterion is MAE. Do not silently change criteria after seeing test results.

Tree importances and linear coefficients are exported separately; they describe fitted behavior, not causation. Features are correlated and importances are not comparable across targets/models without qualification. No further tuning on this final holdout is authorized as fresh evaluation; a new holdout would be needed.

## Unsupervised anomaly experiments

Fit StandardScaler and each detector to 909 complete pH/TDS pairs before 2023, evaluate 228 complete pairs from 2024 onward. Isolation Forest uses 120 trees, seed 42 and contamination 0.05; LOF uses novelty=True, 20 neighbors and contamination 0.05; One-Class SVM uses nu=0.05 and gamma=scale. These operating settings are experimental, not tuned to verified events. No anomaly model is selected as best without labels.

| Algorithm | Flagged / evaluated | Flagged fraction |
| --- | ---: | ---: |
| isolation_forest | 12/228 | 5.2632% |
| local_outlier_factor | 39/228 | 17.1053% |
| one_class_svm | 13/228 | 5.7018% |

Flags represent statistical novelty under a pooled historical reference distribution. Station differences, seasonality, instrument faults and genuine changes can all be flagged; no label confirms contamination. No supervised anomaly accuracy, precision, recall or ROC-AUC is reported. The plot is a distribution of novelty flags, not a safety map.

## Artifacts and reproducibility

Run `python -m ml.src.train` from the repository root using the existing Python 3.12 environment. Configuration, versions, seed 42, provenance, checksums, split rules, row counts and measured results are in `run_manifest.json`. Each local Joblib has an adjacent JSON metadata card. Exact hashes identify files, not trustworthiness; only trusted local artifacts may be loaded. All artifacts are experimental and none are registered with FastAPI or SQL Server. Training code revision records the parent checkout; the milestone Git commit records the final source state.

Run `python -m ml.src.infer MODEL INPUT.json --acknowledge-experimental`. Forecast input contains `station` and complete consecutive `records` with `timestamp`/`value`; use full available same-station history to reproduce the expanding mean. Timestamps retain undeclared source timezone as naive source time. Unknown stations, missing/invalid features and nonfinite values are rejected. Anomaly input supplies direct `feature_ph` and `feature_tds_mg_l` values. Result status is `experimental`, carries model/schema version and limitations, and never grants deployment approval. The public API contract remains unchanged.

No model certifies drinking-water safety, establishes absence of biological/chemical contaminants, or operates physical controls. Domestic, industrial and aquaculture requirements must remain distinct.

## Verification evidence

- ML preprocessing/training/inference integrity suite: **12 passed**. Tests cover strict calendar boundaries, future-perturbation invariance of past features, deterministic seeded fits, training-only scaler statistics, serialization parity, checksum rejection, input/schema validation, history-feature consistency and experimental output contracts.
- Existing backend live SQL Server regression suite: **28 passed**, two existing Starlette deprecation warnings. The first attempt used the sandbox-local LOCALAPPDATA and could not find the configured environment; using the protected normal-user runtime configuration succeeded without printing secrets or changing permissions.
- Existing frontend regression suite: **3 files / 5 tests passed**.
- Combined offline backend plus ML run before the final checksum test: 38 passed, 1 live-DB test skipped; the separate live run above exercised the database test successfully.
- Training notebook executed: **9 cells, 18 outputs exercised**; versioned notebook outputs cleared, reports/charts retained separately. Local Jupyter emitted a transport-encryption warning; execution succeeded.
- Source and processed data, row-level forecast export and Joblib/metadata artifacts remain Git-ignored. Versioned manifest holds provenance/configuration/metrics and artifact checksums, not model binaries or credentials.
