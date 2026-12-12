# ML feasibility and evaluation plan

## Milestone 5 conclusion

The acquired public datasets are useful for source-aware descriptive analysis, but they do **not** support a validated end-to-end water-quality classifier or an operational model for the project's ESP32 sensor stream. There are no verified quality class labels, no paired rows across all five target sensors, no water-level observations, and no source-to-hardware calibration equivalence. No model was fitted in this milestone and no accuracy, forecast, anomaly, or safety score is claimed.

Domestic and industrial deployments have different operating processes and applicable requirements. Future tasks must define the intended setting, jurisdiction, sampling protocol, target and decision use separately. pH, TDS, turbidity, temperature, and water level alone cannot certify drinking-water safety or detect all biological and chemical contaminants.

## Dataset-to-task suitability

| Task | Current support | Decision |
| --- | --- | --- |
| Supervised water-quality classification | Neither acquired source has an accepted target label, so class counts and class imbalance cannot be computed. Physical/chemical compliance classes cannot be manufactured from thresholds without a confirmed jurisdiction, purpose, reference method, and expert-approved policy. Kaggle potability data are candidate-only with inadequate provenance and are not sensor-domain evidence. | **Not ready for supervised training/evaluation.** Obtain traceable lab/reference labels matched to the same water sample and define domestic/industrial targets separately. |
| Forecasting | CWC contains repeated manual pH/TDS observations at 22 stations from 2021 to April 2025, but sampling is irregular, per-site counts/cadence vary, and the source is not the project's real-time ESP32 stream. CPCB turbidity is populated in 66 rows and temperature is empty. | **Limited exploratory forecasting may be studied for CWC site-level pH/TDS only**, with site/time-aware evaluation and horizons matched to observed cadence. It cannot validate high-frequency forecasts, the other sensor features, or deployment transfer. Prefer acquisition of timestamped, calibrated device records before product forecasting. |
| Anomaly detection | CWC offers repeated numeric pH/TDS by station/time. No anomaly labels or verified event explanations are supplied. CPCB turbidity coverage is sparse. | **Exploratory unsupervised screening only** may be evaluated on CWC; no accuracy or operational alert claim is possible without reviewed anomalies, nuisance-event labels, and false-alert analysis. |
| Multivariate sensor fusion | No source contains a complete synchronized set of pH, TDS, turbidity, temperature and water level. CWC and CPCB are distinct collections and cannot be row-joined as a single sample. | **Unsupported by current extracts.** Collect synchronized measurements with stable sample IDs and method/calibration records. |
| Water-level prediction | Neither acquired file contains water-level values. | **Unsupported.** Requires operational sensor data and an explicit forecast target/horizon. |

## Reproducible data preparation

The current pipeline is deterministic and source-specific (`src/preprocess.py`). It checksums each raw CSV, parses the documented timestamp format, preserves raw text/columns, maps only exact direct measurements to canonical columns, retains nulls, flags duplicate groups, and reports malformed numeric/timestamp values. Broad domain screens flag pH outside 0–14 and negative TDS/turbidity but preserve values and rows; these are not regulatory limits. IQR screens likewise retain observations. It does not impute, remove duplicate rows, convert conductivity/solids to TDS, synthesize samples, or join datasets. The source timezone is unknown and is not converted to UTC.

For a future training pipeline:

1. Freeze dataset identifiers, versions, source permission, checksums, label definition and unit/method mapping before a run.
2. Preserve training-data provenance and sample/site/device IDs. Keep imported, hardware, manual, and simulation streams explicitly distinct.
3. Define sample-level grouping before feature engineering. Do not split repeated site/device measurements or overlapping forecast windows across train and test.
4. Use grouped site/device holdout to test transfer and/or chronological rolling-origin evaluation to test future time. Keep one final group or latest period untouched until selection is complete.
5. Fit imputation, scaling, feature selection, calibration, threshold selection and any target encoders inside each training fold only. Preserve an explicit missingness indicator if justified; compare against no-imputation/feature-availability baselines.
6. Record Python/package versions, code revision, source checksums, target/schema versions, split IDs, random seeds, preprocessing, parameters and metrics. Synthetic records may only be used for software-path tests and must never support environmental accuracy claims.

## Proposed model comparisons and metrics (not results)

### Classification — blocked until labels exist

Compare Logistic Regression, Decision Tree, Random Forest, Gradient Boosting, and Support Vector Machine using training-fold-only imputation/scaling where needed. Use stratified group/time-aware folds only if the label counts and group counts allow them. Report sample and group counts, per-class precision/recall, macro-F1, balanced accuracy, confusion matrix, and one-vs-rest PR-AUC where class support justifies it. Assess probability calibration/Brier score only when probabilities are meaningful and calibration is nested within training data. Accuracy alone is insufficient for imbalance. No candidate can be selected before verified targets exist.

### Forecasting — narrow CWC research question only

For pH and TDS separately, compare persistence and a seasonal-naive baseline only if the cadence reveals a defensible seasonal period; consider simple linear/autoregressive regressors only after feature/horizon feasibility. Evaluate MAE and RMSE in the measured unit per forecast horizon and per site, plus coverage and naive-baseline skill. Use rolling-origin or strict forward-chaining within sites; additionally report held-out-site transfer only if enough histories support it. No random row split and no target-derived or future-window leakage. Do not describe source-unit performance as ESP32 performance.

### Anomaly detection — no ground truth currently

Compare robust univariate/statistical screens with Isolation Forest and one-class SVM on a clearly defined training-only reference population. Review alert examples blind to model identity with water-quality/domain expertise. If labeled review data becomes available, report precision/recall at an operational threshold, precision at reviewed top-k, false alerts per site-day, detection delay, and subgroup/site drift. Without event labels, these are review counts and operating characteristics only—not model accuracy. Never route anomaly output to actuators.

## Sensor and safety boundaries

Current external datasets do not document equivalence to the project's specific ESP32 probes, calibration workflow, sample collection, or firmware. Sensor specifications and calibration references are still prerequisites. Report missing measurements as unavailable, not normal. Do not combine domestic and industrial labels without a documented use case and applicable requirements. Model output is decision support only; it is not evidence of potability, regulatory compliance, or contaminant absence. No pump, UV, dosing, valve, or purification command may be driven by these analyses.
