# API contract

## Base paths and response conventions

REST APIs are versioned under `/api/v1`, use JSON `snake_case`, UUID strings, and ISO-8601 timestamps with UTC offsets. Swagger UI is `/api/v1/docs`, OpenAPI JSON is `/api/v1/openapi.json`, and ReDoc is `/api/v1/redoc`. The API's canonical domain term is **site**. Initial `/api/v1/facilities` aliases remain for the first frontend integration contract.

Successful creates return `201`, asynchronous acceptance (when later added) uses `202`, and empty success returns `204`. Errors use `{ "error": { "code": "...", "message": "...", "request_id": "...", "details": [] } }`; validation errors include field paths. Internal exceptions, passwords, bearer/refresh tokens, and device secrets are not returned in errors.

Paged list endpoints cap `limit` at 500. Reading history uses an opaque cursor over descending `(observed_at, id)` order and may filter by start/end, device, and sensor code. Read/query counts and aggregations include the authorized site predicate in SQL; no endpoint fetches a global result and filters it in Python.

## Implemented authentication and profile endpoints

| Method / path | Purpose |
| --- | --- |
| `POST /auth/register` | Creates a password-hashed user; grants no role or site access |
| `POST /auth/login` | Authenticates and issues access/refresh tokens and CSRF cookie |
| `POST /auth/refresh` | Requires refresh cookie plus matching CSRF cookie/header; rotates refresh token |
| `POST /auth/logout` | Revokes the current server-side session |
| `GET /auth/me`, `GET /me` | Returns profile and currently assigned role/site IDs |
| `PATCH /auth/me` | Updates display name |
| `POST /auth/password` | Changes password after current-password verification and revokes all sessions |
| `GET /me/preferences`, `PUT /me/preferences/{key}` | Reads/writes only the signed-in user's JSON preferences |

Access tokens are short-lived (default 15 minutes); refresh sessions default to 7 days and rotate on use. Tokens carry issuer, audience, type, session ID, token ID, and expiry. Server-side session state invalidates access tokens after logout/password change. The access token is returned in the login JSON for in-memory Bearer use and is also set in an HttpOnly cookie for WebSocket authentication. Refresh is HttpOnly; the CSRF cookie is readable so the client can echo it in `X-CSRF-Token`. Argon2id hashes are used for account passwords and device credentials with time cost 3, memory cost 64 MiB, parallelism 2, 32-byte hash, and 16-byte salt. Bootstrap-only admin creation is `python -m backend.app.cli bootstrap-admin`; it prompts interactively, requires the migration URL, and refuses an already assigned administrator. Public registration cannot assign `admin`, `operator`, or `viewer`.

Authentication routes are limited to five requests per minute per client IP; device telemetry/heartbeat/acknowledgement routes are limited to 120 requests per minute per client IP. The sliding-window limiter runs before route dependencies and is in-process; production multi-worker deployments need a shared rate-limit store before scale-out. Configure explicit browser origins in `CORS_ORIGINS`; wildcard origins are rejected when credentials are enabled. Payloads are bounded by `MAX_PAYLOAD_BYTES`.

### First-run onboarding and site provisioning

The frontend may persist an `onboarding` user preference through `PUT /api/v1/me/preferences/onboarding`. It records only the user's chosen experience, connection mode, site draft, and completion state. A preference is not an authorization grant, device, or telemetry source. Returning users use the saved completion state to skip first-run onboarding.

Domestic users may create one site using `POST /api/v1/sites/domestic` with `{name, timezone_name, connection_mode}`. The authenticated user receives the `owner` site role for that new site only. The endpoint does not grant any global role. Owners may grant or remove `operator` and `viewer` memberships for existing users, but only on sites they own; they cannot grant `owner` or global administrator privileges.

Industrial users submit `{site_name, timezone_name, connection_mode}` to `POST /api/v1/sites/provisioning-requests`. The request creates no site access until a global administrator reviews it. The requesting user can read their own requests from `GET /api/v1/sites/me/provisioning-requests`. Administrators review pending requests with `GET /api/v1/sites/admin/provisioning-requests` and approve or reject them through the corresponding `/.../{request_id}/approve` and `/.../{request_id}/reject` routes. Approval creates the industrial site and grants the requester `owner` within that site only.

Device registration and telemetry still require authorized site membership. Choosing hardware during onboarding does not create a device or enable actuators. Choosing simulation creates no observations; submitted simulated records must use the operator-authorized site ingestion endpoint and explicit `source_kind='simulated'` provenance. Usage type never grants authorization.

## Sites, devices, telemetry, analytics, operations

`/sites` is canonical. The first frontend contract used `/facilities`; read aliases for that vocabulary are retained.

| Method / path | Purpose |
| --- | --- |
| `GET /sites` (`GET /facilities`) | List only sites the user can access (global administrators see all) |
| `POST /sites` | Global administrator creates a domestic/industrial site |
| `POST /sites/domestic` | Signed-in user creates a domestic site and receives owner membership on that site only |
| `POST /sites/provisioning-requests` | User requests industrial-site provisioning pending administrator review |
| `GET /sites/me/provisioning-requests` | List only the current user's industrial requests |
| `GET /sites/admin/provisioning-requests` | Global administrator lists pending industrial requests |
| `POST /sites/admin/provisioning-requests/{request_id}/approve`, `/reject` | Administrator reviews a request; approval creates a site and site-scoped owner membership |
| `GET/PATCH /sites/{site_id}` | Read or update site metadata with viewer/operator permission |
| `GET/POST /sites/{site_id}/memberships`, `DELETE .../{user_id}` | Global admin or site owner manages only operator/viewer membership within the authorized site |
| `GET/POST /sites/{site_id}/devices` (`GET /facilities/{site_id}/devices`) | Site-scoped device inventory and provisioning |
| `PATCH /sites/{site_id}/devices/{device_id}` | Rename or disable/enable a device |
| `GET/POST /devices/{device_id}/sensors?site_id=...` | Read/configure supported sensor slots |
| `POST /devices/heartbeat` | Device-authenticated heartbeat and firmware report |
| `POST /devices/{device_id}/readings:batch` | Device-authenticated idempotent telemetry using the per-device sequence |
| `POST /sites/{site_id}/readings:batch` | Operator-authenticated manual/imported/simulated observations with an explicit source label; never hardware data |
| `GET /sites/{site_id}/readings` (`GET /facilities/{site_id}/readings`) | Filtered/cursor-paged batch history |
| `GET /sites/{site_id}/readings/latest` | Latest observed record per sensor parameter |
| `GET /sites/{site_id}/summary` (`GET /facilities/{site_id}/summary`) | Observed readings, open-alert count, device counts and latest observed timestamp; no safety score |
| `GET /sites/{site_id}/reports/readings` | Descriptive statistics for valid observed values in a bounded time window |
| `GET /sites/{site_id}/predictions`, `GET .../predictions/status` | Site-scoped persisted predictions and explicit model status |
| `GET/POST /sites/{site_id}/alerts`, `POST .../{alert_id}/acknowledge`, `POST .../resolve` | Site-scoped alert record, acknowledgement and resolution |
| `GET/POST /sites/{site_id}/purification-cycles` | Record treatment history and before/after batch references; never actuates equipment |
| `GET /sites/{site_id}/filters` | List active filter assemblies and their latest recorded service event |
| `GET/POST /sites/{site_id}/filter-maintenance` | Record inspection, cleaning, replacement or other maintenance |
| `GET/POST /devices/{device_id}/sensors/{sensor_id}/calibrations` | Site-scoped calibration history |
| `GET /sites/{site_id}/notifications`, `POST /notifications/{id}/read` | Read only notifications belonging to the signed-in user and authorized site |
| `GET /sites/{site_id}/devices/{device_id}/commands` | Read-only command history |
| `POST /devices/commands/{command_id}/acknowledgement` | Device acknowledgement for an already-sent command; command creation/actuator dispatch are disabled |

`admin` is a global role. `owner`, `operator`, and `viewer` are site-scoped roles in `site_memberships`; the `owner` role is limited to domestic self-service creation or administrator-approved industrial provisioning. Owners can manage operator/viewer membership within their owned site only. Operators can mutate only authorized sites; viewers are read-only. Admin bypass is explicit. An inaccessible site returns 404 to avoid tenant enumeration. Device ingestion resolves device and site from its credentials; a client cannot assign a site ID. Public registration cannot grant roles.

## Telemetry contract

```json
{
  "schema_version": "1",
  "device_id": "<registered-device-uuid>",
  "sequence": 42,
  "observed_at": "2026-12-12T10:30:00Z",
  "readings": [
    {"sensor_code": "ph", "sensor_slot": "default", "value": 7.0, "unit": "pH", "sensor_status": "valid"}
  ]
}
```

The timestamp and decimal above illustrate shape only; they are not a measurement or recommended threshold. Supported codes/units are pH=`pH`, TDS=`mg/L`, turbidity=`NTU`, temperature=`degC`, water level=`m`. The code requires exact configured canonical units; it does not convert. Every configured sensor slot omitted by a device batch is persisted with `quality_status='missing'` and raw/normalized value `NULL`. Invalid/error statuses preserve any submitted raw value, but no normalized value is asserted. Device batches are marked `hardware`; manual/imported/simulated observations use the separate operator-authenticated site route with required `source_reference` and can never be labeled as hardware. The original payload, sequence, device time, server receive time, schema version, and sensor configuration are stored for provenance. A repeated per-device sequence returns 409.

## WebSocket contract

- `GET /ws/v1/sites/{site_id}` and legacy alias `GET /ws/v1/facilities/{site_id}` upgrade an authenticated socket. Browser origin is checked when present; the access cookie is required.
- User/session and site membership are validated before accept and revalidated every 15 seconds. Authorization loss or access-token expiry closes the connection. A client can send `{"event":"ping"}` and receives `{"event":"pong","schema_version":"1"}`; all other client messages close with policy violation.
- Server events use `{event, event_id, occurred_at, schema_version, data}`. Implemented event names are `reading.created`, `device.connectivity`, `alert.created`, `alert.updated`, and `purification.status`.
- Fan-out is process-local, with no durable queue, replay, cross-process delivery, or ordering guarantee across multiple workers. Reconnecting clients must refetch the REST snapshot and mark stale/disconnected state until new data arrives.

## ML and hardware boundaries

Prediction status is `model_unavailable` with null version until the `ml/` module registers a validated artifact. No probability, confidence, accuracy, water-quality score, or prediction is fabricated. The inference service contract accepts a versioned model output, validates finite values and probability ranges/sums, and persists through a repository interface.

No API creates or dispatches physical commands. The command acknowledgement route only records an acknowledgement for a command already marked `sent`; no route in this milestone marks a command sent. Pumps, UV, dosing, and valves remain outside software control.

## Health and runtime setup

- `GET /health/live` and `/api/v1/health/live` indicate process liveness.
- `GET /health/ready` and `/api/v1/health/ready` execute `SELECT 1` and verify Alembic revision `c6043e1b497f` through the configured runtime `DATABASE_URL`; unavailable or unmigrated SQL Server returns 503.
- The backend runtime identity and migration identity are separate. Alembic refuses to run without `MIGRATION_DATABASE_URL`; see `SQLSERVER_SECURITY_SETUP.md`. TLS/certificate verification is required outside a specifically configured local-development instance.
- Live verification on 2026-12-13 used the normal FastAPI process with `AIWG_RuntimeLogin` against SQL Server. The M4 UI flow covered registration, login, domestic site creation, scoped owner role, profile update, password change, logout, and returning-user login; the disposable account/site and sessions were then removed by the existing maintenance identity. The full backend suite, including SQL Server integration, passed at 28 tests. Alembic reports no pending model operations.

## Milestone 7 additions

See [ML_INTEGRATION.md](ML_INTEGRATION.md) for request fields, authorization, response/error semantics and licensing/input gates. New versioned routes are GET `/sites/{site_id}/models`, POST `/sites/{site_id}/predictions/infer`, and GET `/sites/{site_id}/assessments/{batch_id}?profile=...`. Existing prediction history/status remain compatible. CWC inference remains model_unavailable; no experiment is enabled by default. Batch assessment requires site access. Registry details require a global admin role. Ordinary members receive a restricted response with empty items and comparisons. Inference requires operator/owner/admin and experimental requests require global admin. Assessment is a deterministic single-batch comparison, never stored as an ML prediction. All HTTP errors use the established request-ID envelope.

## Milestone 8 — recommendations and isolated treatment simulation

All paths remain under `/api/v1`; no physical command creation or dispatch route exists.

| Method / path | Authorization and behavior |
| --- | --- |
| GET `/sites/{site_id}/treatment-profiles` | Global administrator with site access lists immutable reviewed policy versions. |
| POST `/sites/{site_id}/treatment-profiles` | Global admin with site access creates `{version, policy}`. Policy includes matching site_type/reference, min_water_level_m, capabilities, canonical pH/TDS/turbidity limits, freshness/heartbeat/timeout/service windows and optional trend thresholds. This records review, not hardware approval. |
| GET `/sites/{site_id}/treatment-sessions?limit=50` | Global administrator with site access. Limit 1–100. includes mode/state/version, original input snapshot, decision and ordered transition evidence. No telemetry or cross-site fusion. |
| POST `/sites/{site_id}/treatment-sessions` | Global administrator with site access creates `{request_key, mode, scenario?, input_batch_id?, profile_id?}`. Simulation requires one named synthetic scenario and forbids a batch; observation requires a same-site non-simulated batch and no scenario. |
| POST `/sites/{site_id}/treatment-sessions/{session_id}/transitions` | Global administrator with site access requests `{request_key, expected_version, target, reason}`. Industrial authorization requires a different administrator. Safety rules and mode restrictions cannot be bypassed. |

Targets exposed to users are awaiting_authorization, treatment_simulated, post_treatment_verification, completed and emergency_stop. The service internally records idle/monitoring/assessment/recommendation/fault. Invalid state changes, stale versions, active-session conflicts, conflicting idempotency payloads and expired sessions return 409; inaccessible sites/resources return 404, role denial 403, invalid payload/profile/source 422. Retrying the exact key/payload does not duplicate a session or transition. Updated rows use atomic expected-version predicates and a site/mode active unique index. Every response explicitly includes `physical_control_enabled=false`.

Observation readiness requires a reviewed site profile; there is no guessed industrial or actual-hardware low-level policy. The domestic teaching profile is simulation-only. ML advisory status, deterministic assessment and treatment recommendation are separate response fields; unavailable ML does not break rules. Simulated inputs and workflow completion never create water readings, actual purification cycles, ML predictions or device commands. See `TREATMENT_SAFETY_POLICY.md` for software interlocks and future ESP32 requirements. Readiness now expects Alembic `f8014a7d2001`.

## Customer interface · 8.1

- GET `/sites/{site_id}/connectivity` returns `as_of` in UTC and an `online` list of active device IDs within the configured heartbeat window. Membership is required. A WebSocket connection alone says nothing about equipment status.
- On the readings, summary and reading report GET routes, customer requests use `source_kind=hardware`. The request session applies this condition before pagination and aggregation. Batch displays check the selected site and provenance again. Original unfiltered routes remain available for authorized source review.
- PUT `/me/preferences/show_unread` accepts `{"value":{"enabled":false}}` to hide the bell count. Notification delivery, alert severity and acknowledgement are unchanged.
- The technical interface at `/technical` uses existing authenticated APIs. Treatment profile and session endpoints require the admin role at the HTTP boundary in addition to their existing operational checks. Simulation authorization and hardware safety checks still apply. Diagnostics use visible inventory and ordered treatment transitions. The application cannot read the general SQL audit log.
- The existing authentication rate limit remains in effect. Rapid account changes or reloads can hit the shared five-request window in a minute. A throttled restore now directs the user to wait before trying again.
