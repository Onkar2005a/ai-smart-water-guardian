# Adaptive decision and software safety policy

Milestone 8, decision-v1, reviewed 2026-12-14. This is a recommendation and isolated-simulation implementation. It does not control hardware or certify drinking-water safety.

## Decision inputs and priority

`backend/app/services/treatment_engine.py` is a pure rule engine. The observation adapter in `treatment_sessions.py` resolves one same-site batch, its actual device heartbeat, normalized readings/units/quality, matching sensor calibration validity, historical same-sensor changes, filter service records and existing validated SQL prediction references. It does not invoke CWC models or promote registry states. ML is optional advisory context, visibly separate from parameter assessment and recommendations; it cannot suppress safety blockers.

A real observation decision requires a globally administrator-reviewed same-site TreatmentProfile, including a source/reference, site type, pH/TDS/turbidity operational limits, minimum water level in metres, stage capabilities, freshness, heartbeat and timeout settings. Profiles are immutable versions; a session freezes the exact policy in its input snapshot. No industrial profile or physical low-level threshold is guessed. A synthetic domestic teaching policy is available **only inside simulation**, using the previously documented parameter reference and a deliberately synthetic 0.15 m teaching cutoff; this number is not a hardware operating limit.

Five unambiguous canonical readings are required for treatment readiness. Temperature and water level are operational inputs; temperature is not given a blanket water-quality threshold. Reject missing/invalid/disconnected/out-of-domain values, wrong units, stale/future timestamps and unknown/out-of-date calibration. A heartbeat must be within the reviewed device timeout and not in the future. All installed active filter assemblies require a recorded service within the profile window; absence/unknown maintenance blocks readiness. The default service window (30 days), freshness (120 seconds), heartbeat (300 seconds) and session TTL (120 seconds) are conservative software demonstration defaults subject to profile review, not equipment ratings.

Historical changes use only earlier valid same-site/device/sensor/source records. Profile-defined rate thresholds may require further source/calibration review; no universal rate is invented. Existing validated model references remain advisory and cannot override profile limits, low level, disconnections, stale data or maintenance blockers. See `TREATMENT_CAPABILITIES.md` for stage constraints.

## State machine

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> monitoring
    monitoring --> assessment
    assessment --> monitoring: No treatment recommended
    assessment --> treatment_recommended: Parameter or trend review needed
    treatment_recommended --> awaiting_authorization: Supported simulation only
    awaiting_authorization --> treatment_simulated: Authorized simulation
    treatment_simulated --> post_treatment_verification
    post_treatment_verification --> completed: Workflow review only
    monitoring --> completed: Close review
    treatment_recommended --> completed: Close recommendation review
    awaiting_authorization --> completed: Cancel review
```

Every active state also permits Fault or Emergency stop; those and Completed are terminal. A new session is required after a terminal state. There is no physical treatment-running state or dispatch path. Invalid transitions return 409. Treatment simulated is allowed only in simulation mode with supported recommendations, no unsupported co-occurring requirement, no blockers, and an owner/admin authorization. Industrial simulation requires a reviewed site profile and a different initiating/approving identity. Site operators may initiate/request; viewers are read-only. There is no admin or ML bypass of the physical-control block.

Simulation post-treatment verification explicitly reports no post-treatment measurements. Completed means workflow review completed, not water purified. No simulated efficacy, removal percentage, after-value or drinking-water label is generated. Actual PurificationCycle history remains the existing separately recorded history API and is never populated by a simulation.

## Safety events, concurrency and audit

A unique active site/mode index prevents conflicting sessions; request keys and payload hashes prevent duplicate or conflicting retries. Each action includes expected_version. An atomic SQL update conditioned on site/session/version rejects a competing stale writer. Session change, transition evidence and AuditLog insert share the transaction; interrupted/conflicting actions roll back. Creation retries with the same key/payload return the existing session; key reuse with changed payload returns 409. Transition retries return current state without appending a duplicate event.

Every event stores from/to state, monotonic sequence, reason, UTC time, initiating user (or explicit system timeout identity), and full snapshot/decision evidence. A background reconciler checks expiry every five seconds; each write also checks expiry. Expiry produces Fault and interlocked stage labels. Emergency stop is an application/session software latch; it is terminal and all stages show interlocked. **It does not send an electrical stop signal.** On application/network failure no physical actuator is energized by this software.

The reconciler is process-local. SQL version checks prevent duplicate transitions from concurrent processes, but this is not a certified real-time safety loop. Timeout processing can be delayed by DB/network failure. The future ESP32 must independently enforce low-level/dry-run, hardware emergency stop, watchdog, maximum runtime, relay/valve feedback, power-loss safe state and communication-loss safety. UV dose, flow/pressure, electrical and hydraulic protections are outside current sensors and need local instrumentation and reviewed fail-safe design before actuation.

## Simulation and data boundaries

Eight fixed synthetic scenarios are elevated turbidity, elevated TDS, abnormal pH, low level, sensor failure, device loss, normal monitored values and emergency stop. Scenario inputs exist in treatment session JSON, never water_readings/reading_batches, ML training data, prediction rows, physical command tables or real treatment cycles. Source badges, notices and session history always identify simulation. DB checks prevent a simulation session from binding an observation batch. Observation mode rejects simulated batches. Industrial sites without reviewed profiles remain blocked, including demonstration approval.

Profiles are admin-reviewed via an authenticated site-scoped API; clients cannot edit existing profiles, safety limits or event history. Runtime grants are SELECT/INSERT on treatment profiles/transitions, SELECT/INSERT/UPDATE on sessions; no treatment DELETE or DDL. Existing maintenance, cycle, prediction, calibration and audit entities are reused. Cross-site compound foreign keys reinforce application predicates.
