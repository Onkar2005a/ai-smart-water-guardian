# Milestone 7 integration contract

The live ML output remains unavailable. Nine CWC models are catalogued as experimental only; all have `license_authorized=false`, no reuse evidence and no authorized input batches. Learned forecasts also lack baseline approval. No artifact is deserialized by normal catalog/status requests or blocked inference.

## API additions (all under /api/v1)

| Method / route | Authorization | Behavior |
| --- | --- | --- |
| GET /sites/{site_id}/models | Global administrator for details. Other site members receive empty items and comparison lists. | Nine versioned model metadata cards, explicit availability blockers, experimental flag and actual historical forecast metric comparison. No new inference, artifact bytes, local filesystem paths or site/batch input-authorization bindings. |
| POST /sites/{site_id}/predictions/infer | Same-site operator/owner/admin; experimental additionally global admin | Exact name/version/schema, numeric feature object, same-site batch UUID, dataset checksum, historical_manual context, experimental/persist flags. Returns model_unavailable with reasons while gates fail; no fabricated output or persistence. |
| GET /sites/{site_id}/assessments/{batch_id}?profile=... | Same-site viewer/operator/owner/admin | On-demand deterministic parameter assessment of that batch; separate from ML predictions. Profile selection must match site type; unknown profile returns 422. |

Existing GET /sites/{site_id}/predictions (history, limit 1–500) and /predictions/status remain compatible. History is site-scoped and continues to read actual persisted SQL rows. Catalog has nine small bounded entries; history uses the existing limit contract. Shared HTTP error envelopes and request IDs remain in force. Missing/blocked models return HTTP 200 with status model_unavailable; invalid input returns 422, denied writes 403, cross-site resources 404, unusable trusted artifacts 503.

## Registry and activation controls

`backend/config/model_registry.json` is a reviewed, version-controlled registry snapshot of actual M6 metadata/checksums. It supports experimental, validated, unavailable and retired states independently of license authorization, evidence and forecast baseline review. It contains algorithm, feature schema/names, dataset provenance/rights, training time, runtime versions, conditions, limitations and actual metrics. It does not create or promote SQL ModelVersion rows. Existing SQL statuses remain registered/validated/retired; an approved future validated SQL registration is separately required for persistence. No migration or runtime-permission broadening is necessary.

Trusted artifact root is fixed server-side; clients cannot supply paths. Check the exact bytes' SHA-256 and pinned NumPy/scikit-learn versions before Joblib loading. Registry metadata itself is trusted application configuration; checksums do not make an arbitrary Joblib safe. Only administrators of the local project can change the reviewed catalog; no public promotion or rights-edit endpoint exists.

ML_EXPERIMENTAL_ENABLED defaults false. Even true cannot override unconfirmed rights, inactive/retired state, schema/domain incompatibility or failed forecast baseline gate. The flag does not license datasets. Forecast candidates that failed baseline comparisons remain blocked. Experimental results, if a future independently authorized dataset is reviewed, are read-only; experimental persistence is disabled.

Input authorizations are server-managed registry `authorized_inputs` entries containing site_id, batch_id and features_sha256. The hash is SHA-256 of the validated numeric feature object's sorted compact JSON. A trusted import/feature-engineering review must establish the exact sample history, station/domain, feature computation and source checksum before adding an entry. Caller assertions of dataset provenance are insufficient. The current registry has zero input authorizations, so no CWC inference can execute. The endpoint accepts engineered features matching offline `cwc-offline-v1`; history derivation remains the reviewed offline script, not unverified client telemetry. Shared `ml/src/features.py` ensures numeric/domain checks agree between offline and backend adapters. No generic ESP32 compatibility is inferred.

Validated persistence uses the existing PredictionService and SqlAlchemyPredictionRepository. It validates schema/output, verifies the same-site input batch again and requires a matching validated SQL model version. Experimental rows are not written. Site access is checked before registry/inference/sample data access. No readings, ML outputs or credentials are generated for UI review.

## Frontend

AI Predictions consumes the catalog and existing historical predictions API using TanStack Query. It shows experimental badges, actual held-out comparison metrics/chart, versions, algorithm, features, training dates, checksums, rights blockers and limitations. Forecast chart and novelty history render only from persisted site records; current state is empty. Comparison charts are explicitly historical manual-sample research. Assessment shows the latest single recorded batch, its source and timestamp, and the parameter reference result. Desktop/mobile layouts retain existing premium panels, table scrolling and theme tokens; chart animation respects reduced motion. No run-inference button is offered while no model is authorized.

## Verification

See PROJECT_STATUS.md for final counts. Tests cover missing/retired/restricted models, artifact hash/runtime/path failures, invalid sensor features, rights gates even with experimental enabled, unapproved forecast baseline rejection, schema validation, persistence conditions, same-site batch checks, viewer denial, cross-site 404, deterministic missing/stale/simulated inputs and frontend unavailable/error/metrics states. Live SQL Server CRUD regression uses existing least-privilege runtime identity. No physical control or deployment occurs.

Final verification: backend+ML with live SQL Server **48 passed** (two existing deprecation warnings), frontend **8 passed / 4 files**, typecheck/lint/build passed, pip check clean. Registry and frontend fixtures are explicit software-test data, not experimental water measurements. Production compilation and component states were checked; no browser screenshot/visual review was performed during M7.
