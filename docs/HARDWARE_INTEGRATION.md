# Hardware integration contract (proposal)

No ESP32 firmware, wiring, sensors, actuators, or field measurements are included. Final choices depend on actual board/sensor datasheets and reviewed test conditions.

## Device identity and telemetry

- Every device receives a unique revocable identity; provisioning/rotation must not use shared hard-coded secrets. Store device credentials securely on hardware where supported and never log them.
- Report firmware/schema version, device ID, monotonic sequence, device-observed timestamp, sensor code/value/unit/status, and calibration reference where applicable.
- Backend validates identity, payload size/schema, sequence/replay behavior, configured sensor/unit, timestamps, and quality state before persistence.
- Define TLS transport, certificate/key rotation, offline buffering, retry/backoff, deduplication, clock synchronization, and network-loss behavior after connectivity is selected.
- Device and backend must distinguish sensor failure, disconnected sensor, stale sample, calibration due/unknown, and a valid numerical reading.

## Safety boundary and actuation

Monitoring-only is the assumed milestone-0 scope. No automatic pump, valve, dosing, heater, or other process-control command is part of the proposed API or ML output. If actuation is later approved, conduct hazard analysis and independent review first. Hardware must retain local interlocks, safe default state on communications/power/software failure, limits validated against equipment documentation, manual override, command authentication/expiry/idempotency, audit trail, watchdog, and an explicit test procedure. Cloud/model availability must never be required for a safe local state.

## Integration readiness checklist

- Board model/revision, firmware framework and supported secure boot/update path documented.
- Each sensor model/datasheet, measurand, unit, electrical interface, operating range, stated accuracy, warm-up, sampling limits, and calibration procedure documented.
- Calibration traceability and maintenance process approved; no presumed calibration.
- Power, isolation, enclosure, moisture/EMI, installation environment and maintenance hazards reviewed.
- Transport/device identity, provisioning, revocation, offline/replay behavior, and backend schema version agreed.
- Bench test fixture and independent reference measurements available before system-level claims.

