# Milestone 8 completion and visual review

Reviewed 2026-12-14, Asia/Calcutta. Technical scope: deterministic adaptive recommendations, proposed-stage capability review, software interlocks, explicit state machine, auditable isolated simulations, site profiles, and premium Purification dashboard. No firmware or physical actuator dispatch, no model activation and no treatment efficacy or potability certification.

## Evidence

- Backend and ML regressions: 62 passed including live SQL Server CRUD and treatment workflows; two existing non-failing Starlette deprecation warnings.
- Frontend: TypeScript and ESLint passed; 11 tests across 5 files passed; production build passed.
- SQL: main revision f8014a7d2001; verified pre-migration copy-only backup; 32 user tables, 56 foreign keys; separate migration/runtime identities; isolated full upgrade/downgrade passed; Alembic reports no new operations. Runtime has no sysadmin/db_owner/DDL and new tables have no DELETE grant.
- Pure tests cover all eight scenarios, missing/stale/calibration/maintenance/connection/level interlocks, ML-unavailable behavior, no inappropriate pH/TDS treatment, reviewed trend handling and terminal-state restrictions. Live SQL tests verify event identity/reason/time, retry-key payload conflicts, same-site restrictions, sequential authorization/verification, timeout faults, two competing session snapshots (one stale writer rejected), and zero simulation writes to reading/command tables.
- Browser sign-in used a real disposable domestic-owner account and actual backend. AI Predictions showed actual pH/TDS comparison values, expandable registry metadata, inactive CWC restrictions and genuine empty observation/forecast/history states. Mobile drawer navigation reached Purification.
- Purification browser flow demonstrated elevated-turbidity recommendation, explicit request/authorization, simulated sequence, post-treatment workflow verification and completion. No after-value was generated. Low-level fault and emergency stop were observed. A second active scenario was rejected and friendly conflict feedback was verified. Final emergency state showed all proposed stages interlocked.
- Responsive review used 1440×1000 desktop, 768×1024 tablet and 390×844 mobile overrides. Tablet/mobile document widths after scrollbar were 753/375, equal to scrollWidth; no horizontal document overflow. Tables scroll within their containers. Motion is restricted to illustrated simulation flow and honors prefers-reduced-motion; the browser's normal preference during review was not reduced. No reduced-motion OS setting was changed.
- Browser error review covered actual conflict feedback; failed-fetch states are covered by component tests rather than a claimed real backend outage. Runtime/fetch errors, loading and no-session states remain explicit. Native viewport screenshots were saved; a full-page CDP capture timed out, so viewport captures are used.
- Browser account logged out, then the generated account/site/five simulation sessions were removed via authorized maintenance after asserting zero real devices, readings, commands or cycles. The temporary credential file was removed. Review images retain only synthetic test context. No runtime permissions were widened for cleanup.

## Local screenshots (not committed)

All captures are under `docs/reviews/milestone8/`:

| View | Files |
| --- | --- |
| AI Predictions | predictions-desktop.jpg, predictions-tablet.jpg, predictions-mobile.jpg |
| Purification overview | purification-desktop-overview.jpg, purification-mobile-overview.jpg |
| Purification state review | purification-desktop.jpg, purification-tablet.jpg, purification-mobile.jpg |
| Safety demonstrations | purification-low-level-mobile.jpg, purification-emergency-mobile.jpg, purification-mobile-final.jpg |

The approved dashboard/logo images remain unchanged in docs/design-references. Local preview remains http://localhost:5173; Swagger http://127.0.0.1:8000/api/v1/docs. Sign in with an authorized account; no persistent QA account remains.

## Limits and next approval gate

Actual operating thresholds, sensor/actuator models, calibration evidence, treatment profiles, UV/dose/flow/pressure feedback, local emergency stop, electrical isolation and a reviewed hazard analysis are prerequisites to ESP32 hardware control. Industrial limits require site/process-specific review. CWC licensing/performance gates remain closed. Await approval before ESP32 integration.
