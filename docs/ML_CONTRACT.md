# ML contract (proposal)

Training and evaluation live in `ml/`; online inference is called through the backend. Models are trained in reproducible, explicit jobs, never inside an API request. No dataset, fit model, metric, or safety threshold is supplied by Milestone 2. The backend's current inference response is explicitly `model_unavailable`.

The database supports this contract through `training_datasets` (source/version/license/checksum), `training_runs` (code/runtime/feature/preprocessing versions, split, seed, hyperparameters, library versions and metrics), `training_run_datasets` (dataset role/split reference), and `model_versions` (model/task/schema, artifact URI/checksum and training run). `predictions` link a model version to site/input time-window and output metadata; `prediction_probabilities` stores optional per-class probabilities. These are storage contracts only; the backend has an artifact-registry, output-validation, and prediction-persistence interface, but this milestone trains no model and records no training result.

## Problem tracks

| Track | Candidate comparisons (not selected) | Evaluation considerations |
| --- | --- | --- |
| Water-quality classification | Logistic regression, random forest, gradient-boosted trees; compare calibrated probabilistic variants where appropriate | Class support/imbalance, macro-F1, per-class precision/recall, confusion matrix, calibration, group/time split; label provenance and jurisdiction matter |
| Sensor-reading forecasting | Persistence/seasonal-naive baseline, linear/autoregressive models, tree regressors with lag features; sequence models only if data volume/coverage justify them | MAE/RMSE by horizon, grouped/time-forward validation, coverage and sensor/site generalization; benchmark against naive baseline |
| Anomaly detection | Robust statistical baselines, Isolation Forest, one-class SVM; reconstruction approaches only with sufficient representative data | Reviewable false-alert rate, precision at reviewed alerts, detection delay, drift and site-specific behavior; unlabeled anomaly claims require expert review |

These are candidates, not results or commitments. Select a model only after data audit, task definition and validation; retain a simple baseline for comparison.

## Data and validation requirements

- Dataset card records source URL/organization, access date, license/terms, version/checksum, collection population/sites, sensors, units, sampling, calibration, missingness, label creation, known bias, and permitted use.
- Do not fabricate or silently augment real measurements. Clearly mark simulated data as simulation and never use it as real-world evidence.
- Split by site/device/time as appropriate to intended deployment; prevent overlapping windows, repeated devices, preprocessing, and target leakage across folds.
- Fit imputation, scaling, feature selection and threshold selection on training folds only. Tune with nested or otherwise leakage-safe validation and keep a final held-out period/group untouched until final evaluation.
- Report sample counts, split method/seed, label distribution, metrics and confidence/uncertainty where justified. Do not report only accuracy for imbalanced classes.
- Evaluate subgroup/site/device and temporal drift where supported by sample size; state gaps explicitly.

## Reproducibility and artifact metadata

Each run records code revision, Python and package versions, data identifiers/checksums/license, feature and target schema versions, preprocessing, split IDs/strategy, random seeds, hyperparameters, metrics, and training timestamp. Serialize with Joblib only trusted artifacts; loading untrusted pickle/joblib can execute code. Version and checksum artifacts; do not commit large/private datasets or credentials.

## Inference interface

Input: `model_name`, exact `model_version`, `feature_schema_version`, and a validated feature object with source measurement IDs and observation window. Output: prediction value/class, output unit/label semantics, optional calibrated probability/interval only when validated, model version, `generated_at`, input window, quality/limitations flags, and status. Reject incompatible schemas and missing required features explicitly. Persist model-derived output separately from observed telemetry. Backend `PredictionService` exposes registry and repository protocols, validates finite numeric outputs and class probability bounds/sums, and persists only when both a validated registry and repository are supplied. With neither available it returns `model_unavailable` and does not create a prediction row.

## Safety boundary

Model outputs are decision support and must not be rendered as proof of potability or regulatory compliance. Do not expose an overall safe/unsafe claim without a separately approved use definition, evidence, validated policy, and qualified review. ML inference never commands pumps, valves, dosing, or other actuators.

