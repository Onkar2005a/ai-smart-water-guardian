# ML contract (exploratory models trained; integration pending)

Dataset intake, preprocessing, EDA, evaluation design, and later training live in `ml/`; online inference is called through the backend. Models are trained in reproducible, explicit jobs, never inside an API request. Milestone 5 acquired two NWDP source extracts and profiled them; no model was fitted and no accuracy, forecast, anomaly, or safety score is claimed. Current dataset cards and feasibility conclusions are in `ml/DATASETS.md` and `ml/FEASIBILITY_REPORT.md`. The backend's current inference response remains explicitly `model_unavailable`.

The database supports this contract through `training_datasets` (source/version/license/checksum), `training_runs` (code/runtime/feature/preprocessing versions, split, seed, hyperparameters, library versions and metrics), `training_run_datasets` (dataset role/split reference), and `model_versions` (model/task/schema, artifact URI/checksum and training run). `predictions` link a model version to site/input time-window and output metadata; `prediction_probabilities` stores optional per-class probabilities. These are storage contracts only; the backend has an artifact-registry, output-validation, and prediction-persistence interface, but this milestone trains no model and records no training result.

## Problem tracks

| Track | Candidate comparisons (not selected) | Evaluation considerations |
| --- | --- | --- |
| Water-quality classification | Logistic regression, random forest, gradient-boosted trees; compare calibrated probabilistic variants where appropriate | Class support/imbalance, macro-F1, per-class precision/recall, confusion matrix, calibration, group/time split; label provenance and jurisdiction matter |
| Sensor-reading forecasting | Persistence/seasonal-naive baseline, linear/autoregressive models, tree regressors with lag features; sequence models only if data volume/coverage justify them | MAE/RMSE by horizon, grouped/time-forward validation, coverage and sensor/site generalization; benchmark against naive baseline |
| Anomaly detection | Robust statistical baselines, Isolation Forest, one-class SVM; reconstruction approaches only with sufficient representative data | Reviewable false-alert rate, precision at reviewed alerts, detection delay, drift and site-specific behavior; unlabeled anomaly claims require expert review |

These are candidates, not results or commitments. Select a model only after data audit, task definition and validation; retain a simple baseline for comparison. The current NWDP extracts have no accepted quality labels, and their manually sampled records do not establish equivalence to ESP32 telemetry. Supervised classification is blocked. CWC site-level pH/TDS supports only a narrowly scoped exploratory forecasting/anomaly study, subject to cadence and source-rights review. CPCB turbidity is sparse (66/1,393); its temperature field is empty. No acquired source contains a synchronized five-sensor set or water-level readings. See `ml/FEASIBILITY_REPORT.md` for task-specific readiness and metric plans.

## Data and validation requirements

- Dataset card records source URL/organization, access date, license/terms, version/checksum, collection population/sites, sensors, units, sampling, calibration, missingness, label creation, known bias, and permitted use.
- Do not fabricate or silently augment real measurements. Clearly mark simulated data as simulation and never use it as real-world evidence.
- Preserve each public source independently unless stable sample identity proves measurements belong to the same sample. Conductivity and total-solids fields are not TDS proxies in the current pipeline.
- Dataset cards record publisher/source URLs, stated license metadata, acquisition date, local checksum, source dimensions, collection method as described, canonical measurement availability, sampling/timezone caveats, and limitations. The two portal resources label terms “Other (Open)” without a standard license text; do not redistribute the raw files until reuse terms are confirmed.
- Split by site/device/time as appropriate to intended deployment; prevent overlapping windows, repeated devices, preprocessing, and target leakage across folds.
- Fit imputation, scaling, feature selection and threshold selection on training folds only. Tune with nested or otherwise leakage-safe validation and keep a final held-out period/group untouched until final evaluation.
- Report sample counts, split method/seed, label distribution, metrics and confidence/uncertainty where justified. Do not report only accuracy for imbalanced classes.
- Evaluate subgroup/site/device and temporal drift where supported by sample size; state gaps explicitly.

## Reproducibility and artifact metadata

Each future run records code revision, Python and package versions, data identifiers/checksums/license, feature and target schema versions, preprocessing, split IDs/strategy, random seeds, hyperparameters, metrics, and training timestamp. `ml/requirements.lock.txt` records the installed Python 3.12 ML/EDA dependency closure for this Windows development environment. Serialize with Joblib only trusted artifacts; loading untrusted pickle/joblib can execute code. Version and checksum artifacts; do not commit large/private datasets or credentials. Current raw and processed source files and future model artifacts are Git-ignored.

## Inference interface

Input: `model_name`, exact `model_version`, `feature_schema_version`, and a validated feature object with source measurement IDs and observation window. Output: prediction value/class, output unit/label semantics, optional calibrated probability/interval only when validated, model version, `generated_at`, input window, quality/limitations flags, and status. Reject incompatible schemas and missing required features explicitly. Persist model-derived output separately from observed telemetry. Backend `PredictionService` exposes registry and repository protocols, validates finite numeric outputs and class probability bounds/sums, and persists only when both a validated registry and repository are supplied. With neither available it returns `model_unavailable` and does not create a prediction row.

## Safety boundary

Model outputs are decision support and must not be rendered as proof of potability or regulatory compliance. Do not expose an overall safe/unsafe claim without a separately approved use definition, evidence, validated policy, and qualified review. ML inference never commands pumps, valves, dosing, or other actuators.

## Milestone 5 data evidence

- NWDP CWC Andhra Pradesh manual chemistry extract: 1,434 × 52; 22 stations; 1,432 direct pH and 1,414 direct TDS values; 2021-01-01 through 2025-04-21. Source timezone is unspecified.
- NWDP CPCB Andhra Pradesh manual physical extract: 1,393 × 25; 214 stations; 66 direct turbidity values, no populated temperature; actual file coverage is 2021 despite the resource title's 2021–2025 range.
- Neither file contains an accepted quality target. No cross-source join, imputation, duplicate deletion, outlier deletion, TDS proxy conversion, or model training was performed. Exact file checksums and source links are in `ml/DATASETS.md`; actual EDA outputs are in `ml/reports/eda/`.
- The preprocessing pipeline retains source/canonical numeric values while adding nullable coarse screens for pH outside 0–14 and negative TDS/turbidity. These are not regulatory or safety thresholds; no screened values or rows are silently dropped. Temperature and water-level limits remain undefined pending source/sensor specifications.
- Current regression tests cover parser integrity on explicitly labeled inline fixtures; they do not represent observed water measurements.


## Milestone 6 exploratory model boundary

Nine scikit-learn pipelines are trained and saved locally under `ml/models/exploratory/`: Linear Regression, Random Forest Regressor and Gradient Boosting Regressor for pH and TDS, plus Isolation Forest, novelty LOF and One-Class SVM. Persistence and three-sample moving average are compared as baselines. All files are experimental, excluded from Git, and not registered in FastAPI/SQL Server. The live status remains `model_unavailable`.

Classification remains blocked: additional Zenodo/Mendeley/UCI/Kaggle/research review did not establish independent, hardware-compatible verified labels. CWC rights metadata remains Other (Open), with artifact redistribution/commercial scope unresolved. Local research results and attribution are documented in `ml/reports/training/DATASET_RESEARCH.md`; no artifact or raw extract is distributed.

Forecast schema `cwc-offline-v1` uses current, lag1, lag2, mean3, std3, backward rate/day, expanding station mean, and origin-month sine/cosine. Forecasts target the next recorded same-station manual observation, not a fixed time horizon or ESP32 stream. Train targets precede 2023; validation origins/targets fall within 2023; test origins are from 2024 onward. Cross-boundary pairs are excluded. Only prior/current observed history is used; scalers fit train only. Earlier missing values remain missing and are skipped by expanding mean; latest three consecutive source observations must be complete. No unseen-station support or hardware generalization is claimed.

Offline `ml.src.infer` loads only named trusted local checksummed files, requires explicit experimental-use acknowledgement, rejects invalid/missing/nonfinite inputs, derives features from history, and returns `status=experimental`, schema/model version, task/unit/horizon, limitations, and `deployment_approved=false`. Anomaly decision scores are not probabilities, and novelty flags do not confirm contamination. No actuator integration exists. Backend API contracts have not changed.

Validation MAE selected Random Forest for pH, but final-test MAE was worse than both baselines. TDS validation selected persistence. No learned forecast or anomaly detector is deployment approved. Actual metrics, chronological folds, per-station results, feature ablations, charts, notebook, configuration and artifact checksums are documented in `ml/reports/training/TRAINING_REPORT.md` and `run_manifest.json`. Approval is required before ML-backend integration; deployment validation and source reuse clearance remain additional gates.

## Milestone 7 integration

M6 exploratory training is approved with limitations. Central registry, gated FastAPI inference, deterministic assessment and frontend research evidence are implemented; see `ML_INTEGRATION.md`, `PARAMETER_ASSESSMENT.md` and `ESP32_DATA_AND_RETRAINING.md`. Registry states are experimental/validated/unavailable/retired, independent of confirmed reuse, baseline performance and input authorization. The nine CWC entries remain experimental, reuse unconfirmed, unapproved baseline, and have no authorized input bindings. The feature-object digest binds future reviewed inputs to exact sites/batches; caller provenance claims alone are insufficient.

Experimental inference defaults off and additionally requires a global administrator, rights evidence, compatible input schema/domain and reviewed input provenance. No CWC artifact is activated or promoted. Existing SQL model statuses are preserved without migration; validated persistence additionally requires a matching validated SQL registration and same-site batch. Experimental persistence is disabled. Offline and API feature validation share `ml/src/features.py`.

New endpoints: site-scoped GET /models, POST /predictions/infer, GET /assessments/{batch_id}, alongside existing history/status. The frontend displays actual historical evaluation and registry metadata while forecast/anomaly site history stays empty unless real authorized persisted records exist. Domestic indicative parameter-reference assessment is deterministic and separate from ML; industrial profiles are not guessed. No water safety certification, physical control or new training labels are produced.
