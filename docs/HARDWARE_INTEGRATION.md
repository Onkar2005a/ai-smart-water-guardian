# Hardware integration contract

No ESP32 firmware, wiring, sensors, actuators, or field measurements are included. Final choices depend on actual board/sensor datasheets and reviewed test conditions.

## Device identity and telemetry

- Every device receives a unique revocable identity; provisioning/rotation must not use shared hard-coded secrets. Store device credentials securely on hardware where supported and never log them.
- Report firmware/schema version, device ID, monotonic sequence, device-observed timestamp, sensor code/value/unit/status, and calibration reference where applicable.
- Backend validates identity, payload size/schema, sequence/replay behavior, configured sensor/unit, timestamps, and quality state before persistence.
- Backend provisioning currently returns a random one-time device secret and stores an Argon2id hash. The `X-Device-Key-ID` and `X-Device-Secret` headers authenticate heartbeat, telemetry, and acknowledgements. Rotate/revoke support and ESP32 secure storage still require a hardware-specific review.
- Implemented telemetry is `/api/v1/devices/{device_id}/readings:batch`: site is derived from the credentialed device; per-device sequence is unique; units must exactly match the configured catalog; omitted configured slots are persisted as NULL with `missing`; `hardware` provenance and the original payload are retained. No conversions or water-quality limits are assumed.
- Dashboard WebSockets deliver `reading.created`, `device.connectivity`, `alert.*`, and `purification.status`; events are process-local and not replayed.
- Define TLS transport, certificate/key rotation, offline buffering, retry/backoff, deduplication, clock synchronization, and network-loss behavior after connectivity is selected.
- Device and backend must distinguish sensor failure, disconnected sensor, stale sample, calibration due/unknown, and a valid numerical reading.

## Safety boundary and actuation

Monitoring-only remains the implemented scope. There is no command creation or dispatch route. A device may acknowledge only a command already marked `sent`; this API milestone never marks a command sent. No automatic pump, valve, dosing, heater, or other process-control command is part of the API or ML output. If actuation is later approved, conduct hazard analysis and independent review first. Hardware must retain local interlocks, safe default state on communications/power/software failure, limits validated against equipment documentation, manual override, command authentication/expiry/idempotency, audit trail, watchdog, and an explicit test procedure. Cloud/model availability must never be required for a safe local state.

## Integration readiness checklist

- Board model/revision, firmware framework and supported secure boot/update path documented.
- Each sensor model/datasheet, measurand, unit, electrical interface, operating range, stated accuracy, warm-up, sampling limits, and calibration procedure documented.
- Calibration traceability and maintenance process approved; no presumed calibration.
- Power, isolation, enclosure, moisture/EMI, installation environment and maintenance hazards reviewed.
- Transport/device identity, provisioning, revocation, offline/replay behavior, and backend schema version agreed.
- Bench test fixture and independent reference measurements available before system-level claims.


## Milestone 8 extension — no physical dispatch

The application now evaluates reviewed treatment recommendations and demonstrates a simulation-only state machine. See `TREATMENT_SAFETY_POLICY.md` and `TREATMENT_CAPABILITIES.md`. No API writes a physical DeviceCommand or marks one sent. Proposed pump/relay/UV/valve buttons stay disabled. Session emergency stop is a terminal software review/simulation state and does not transmit an electrical stop signal.

Simulation uses isolated synthetic session snapshots and never creates hardware telemetry or measured after-values. Sediment/carbon/UV cannot be assumed to correct TDS/pH. UV needs independent dose/transmittance/flow and microbiological evidence not present in the five sensor stream. Domestic teaching level/freshness/service values are not approved equipment settings. Industrial and actual-hardware profiles require named, reviewed site-specific rules and minimum-water-level datum/range.

Before any ESP32 actuation milestone: approve a device-specific hazard analysis, independent low-level/dry-run interlock, local latching emergency stop, watchdog/max-runtime timers, sensor disconnection and calibration checks, safe power/communications-loss states, pressure/flow/UV/electrical protections, relay/valve feedback and manual override. Those safeguards must operate locally without backend or ML availability. Current server timeout reconciliation is not a replacement for local safety. Milestone 8 does not implement firmware, wiring, physical interlocks or validated treatment effectiveness.
