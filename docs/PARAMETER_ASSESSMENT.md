# Parameter reference profiles and scientific limits

Research reviewed 2026-12-14 (Asia/Calcutta). Profiles are deterministic, versioned configuration in `backend/config/assessment_profiles.json`; they do not use an ML model, create labels for training, persist prediction rows, or command equipment.

## Domestic reference

The [government-hosted IS 10500:2012 table](https://cdnbbsr.s3waas.gov.in/s3kv05490a72cc62eb6a6f7191120a4e0a/uploads/2025/02/2025020974.pdf) lists acceptable pH 6.5–8.5 (at 25°C), total dissolved solids 500 mg/L maximum and turbidity 1 NTU maximum. These three acceptable limits are used for an **indicative parameter comparison**, not certification or a comprehensive current legal compliance determination. The alternate-source permissible maxima are not substituted for acceptable limits. Temperature and water level are not assigned a drinking-water safety threshold.

The stored profile includes the source URL, review date, units and limitations. Confirm the applicable amended standard, probe temperature compensation, reference-method equivalence, sampling location and governing jurisdiction with a qualified reviewer before operational decisions. Reading quality `valid` is a recorded acquisition flag, not independent proof of calibration or laboratory equivalence. Results do not assert that these conditions have been verified.

## Industrial reference research

[CPCB's Environmental Standards compilation](https://cpcb.nic.in/openpdffile.php?id=UHVibGljYXRpb25GaWxlLzY4Nl8xNTcxMzgzNDAxX0Vudmlyb25tZW50YWwgU3RhbmRhcmRzLnBkZg%3D%3D) distinguishes discharge destinations and contains general effluent pH reference limits. Sector-specific rules, treatment purpose, receiving-water conditions and consent/permit conditions can differ. General effluent limits are not universal industrial process-water limits. The project's site records do not yet establish those contexts, so **no industrial profile is enabled by default**. Industrial requests return insufficient data / no reference profile. A server-managed profile requires a named process/use, jurisdiction, applicable permit, source/edition, units, reviewed limits and a profile version; apply it only to a matching site type. There is no client API to edit limits.

## Assessment semantics

- Only one authorized reading batch is assessed; measurements from different batches, devices, times or sites are not fused. Multiple rows for the same parameter are treated as ambiguous rather than arbitrarily selected.
- Missing/null values, invalid/uncalibrated quality, unit mismatch, ambiguous rows, samples older than 24 hours, simulated data, and parameters without a reference limit remain insufficient. The 24-hour age rule is a conservative product freshness policy, not a regulatory sampling interval.
- Each configured parameter is `acceptable_measured_parameter`, `abnormal_measured_parameter`, or `insufficient_data`. Overall state is abnormal if any configured parameter is abnormal, acceptable only when every configured parameter has usable in-range data, otherwise insufficient. Unassessed temperature/water level remain explicitly insufficient even when the three referenced parameters are acceptable.
- Deterministic assessment results cannot certify drinking-water safety. Microbiological contamination, heavy metals, pesticides and many other hazards are not excluded by these sensors. No blanket safe/unsafe or potability claim is returned.
