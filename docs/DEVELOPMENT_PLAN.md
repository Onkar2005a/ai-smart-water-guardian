# Development plan

The project proceeds milestone by milestone. Verify each milestone against its acceptance criteria, report evidence and unresolved issues, and wait for explicit user approval before starting the next milestone.

## Milestone 0 — Shared foundation (current)

**Scope:** inspect workspace/tools, initialize version control, create module directories, environment templates, and shared contracts. No application feature or ML training.

**Exit criteria:** required directories and documents exist; tool availability and limitations are recorded; responsibilities, proposed interfaces, risks, and pending decisions are explicit; user reviews and approves the foundation.

## Milestone 1 — Requirements and data/device decisions

Confirm target use cases for domestic and industrial settings; sensors, ranges, units, calibration, sampling and connectivity; users/roles and tenant boundaries; water-quality labels and intended interpretation; datasets, provenance and licenses; privacy/retention; and whether any physical actuation is in scope. Produce reviewed requirements and threat/safety assumptions.

## Milestone 2 — Database and backend foundation

Create the SQL Server schema and Alembic migrations, authentication/authorization skeleton, validation/error conventions, configuration handling, and contract-level API skeleton. Verify against an available SQL Server instance and document the exact engine/driver version.

## Milestone 3 — ML data and evaluation pipeline

Document sourced datasets and licenses; profile missingness, units, coverage, and label provenance; establish grouped/time-aware leakage-safe validation. Compare appropriate classification, forecasting, and anomaly-detection baselines against documented metrics and operational constraints. Train only on approved data; save reproducible artifacts and metadata. Do not publish unsupported safety claims.

## Milestone 4 — Hardware telemetry integration

Implement device identity/provisioning and sensor telemetry only after board, sensor, calibration, transport and security decisions. Exercise malformed, stale, disconnected, replayed and out-of-range payloads. Validate safe local behavior before considering any actuator path.

## Milestone 5 — Frontend dashboard

Implement responsive dashboard from the approved reference and `DESIGN_SYSTEM.md`. Integrate REST/query state and live socket status; include accessible loading, empty, stale, error, and connection states. Respect reduced motion and distinguish measured, estimated, and flagged values.

## Milestone 6 — End-to-end verification and handoff

Verify documented API/database/ML/hardware contracts together, security boundaries, failure modes and setup instructions. Record observed evidence and limitations. Do not deploy without a separately approved target and release plan.

## Proposed parallel ownership

Four development chats may own frontend, backend, database, and AI/ML respectively. Each must read the shared contracts before changing its module, record contract changes for review, and avoid editing another module's ownership without coordination. Hardware is a cross-cutting integration owner/track; tests verify shared contracts. Parallel implementation begins only after milestone 0 approval and prerequisite decisions.

## Acceptance / change control

- Each milestone has a named scope, acceptance evidence, and unresolved-risk list.
- Contract changes update the owning contract document and affected module notes in the same milestone; notify all module owners before dependent implementation proceeds.
- Use documented dataset versions/checksums and fixed seeds where supported. Record library/runtime versions and evaluation splits.
- No fabricated data, metrics, calibration, sensor state, or drinking-water safety claim.
- Hardware automatic-control proposals require explicit interlocks, local fail-safe behavior, manual override, safe state, and a separately reviewed hazard analysis before implementation.

## Open decisions / prerequisites

1. Approved dashboard reference image is not present in the workspace/context; attach or locate it before visual implementation.
2. SQL Server server/edition/version, instance name, database provisioning, ODBC driver version, and authorized development credentials are unconfirmed.
3. Supported water sensors, exact units, calibration sources/schedule, accuracy and operating ranges are unknown.
4. Target classification label, governing jurisdiction/standard, intended users and acceptable use are unknown; do not infer safety from model output.
5. No approved dataset, source, license, provenance, or prediction horizon has been selected.
6. Industrial/domestic tenant separation, user roles, data retention, network topology, and deployment target need decisions.
7. ESP32 board revision, firmware toolchain, sensor wiring, device authentication, transport, offline buffering, and actuator scope are unknown.
8. Actual development chats/owners are not yet assigned; shared documentation is the coordination baseline.

