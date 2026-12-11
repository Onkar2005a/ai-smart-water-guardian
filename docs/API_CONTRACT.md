# API contract (proposal)

Versioned REST base path: `/api/v1`. JSON request/response bodies use `snake_case`; timestamps are ISO 8601 UTC with `Z` or explicit offset. IDs are UUID strings. This is a proposed integration contract, not an implemented API.

## Common response conventions

- Standard success status codes; create returns `201`, accepted asynchronous work `202`, empty successful delete `204`.
- Error body: `{ "error": { "code": "VALIDATION_ERROR", "message": "...", "request_id": "...", "details": [] } }`. Do not return stack traces or secrets.
- Pagination uses opaque `cursor` and bounded `limit`; readings sort by `observed_at` then stable ID.
- All facility/device/readings routes require authenticated, facility-scoped authorization.
- Idempotent device ingestion requires a documented idempotency key or device sequence strategy.

## Proposed endpoints

| Method / path | Purpose |
| --- | --- |
| `POST /auth/login` | Verify credentials and issue short-lived access token; refresh/session policy still to be decided |
| `POST /auth/refresh` | Rotate/refresh session if adopted; token storage/revocation semantics must be specified |
| `GET /me` | Current principal and permitted facility scopes |
| `GET /facilities` | Facilities visible to principal |
| `GET /facilities/{facility_id}/devices` | Authorized device inventory/status |
| `POST /devices/{device_id}/readings:batch` | Authenticated device telemetry ingestion; validate schema/version, units, timestamps, and replay/idempotency |
| `GET /facilities/{facility_id}/readings` | Time-range filtered, cursor-paginated observed readings |
| `GET /facilities/{facility_id}/summary` | UI summary with observed time and staleness metadata; computation definition TBD |
| `GET /facilities/{facility_id}/predictions` | Versioned model outputs, provenance, horizon, uncertainty, and limitations |
| `GET /ws/v1/facilities/{facility_id}` | Authenticated WebSocket stream, subscription authorization enforced server-side |

## Telemetry payload (proposed shape)

```json
{
  "schema_version": "1",
  "device_id": "uuid",
  "sequence": 123,
  "observed_at": "2026-12-11T10:30:00Z",
  "readings": [
    {"sensor_code": "configured-code", "value": 0.0, "unit": "configured-unit", "sensor_status": "ok"}
  ]
}
```

The example's numeric value and timestamp are schema illustration only, not a measurement, acceptable range, or threshold. Replace the placeholder sensor code/unit with a documented catalog entry. Batch limits, payload signing, device authentication and accepted status values remain to be agreed.

## WebSocket event envelope (proposed)

```json
{
  "event": "reading.created",
  "event_id": "uuid",
  "occurred_at": "2026-12-11T10:30:01Z",
  "schema_version": "1",
  "data": {"reading_id": "uuid", "device_id": "uuid", "observed_at": "2026-12-11T10:30:00Z"}
}
```

Define heartbeat, reconnect/backoff, replay window, ordering, authorization expiry, and event retention before implementation. The UI must mark disconnects and stale data rather than silently presenting the last event as current.

## Security and validation

JWT signing key and token policy are server-only configuration. Hash passwords with Argon2id using a maintained library and documented parameters. Rate-limit authentication and ingestion. Validate authorization per object and socket subscription, enforce payload size/schema limits, and avoid logging tokens, passwords, or device secrets. TLS is required outside a trusted local-development setup.

### Required site-authorization rule

The schema grants no implicit site access. On every site-owned route, the backend must resolve the authenticated user's `site_memberships` and reject an unauthorized site before reading or writing data. Put the allowed-site predicate in the SQL query (including joins, counts, summaries, exports, predictions and alert lookups); never fetch a global result and filter it in application memory. Device ingestion must resolve the registered device to its site rather than trust a client-supplied site. WebSocket authorization must be checked before accept/subscription and revoked or revalidated when session/scope expires. Return a non-enumerating authorization error for inaccessible site IDs. These rules are requirements for the future backend; authentication endpoints are not implemented in this milestone.

