# Product brief — AI Smart Water Guardian

## Confirmed product

AI Smart Water Guardian is a domestic and industrial water-quality monitoring and decision-support application. It records observations from configured sensors, displays provenance and data freshness, and is intended to prepare for future predictions using models trained by this project. It does not certify water as safe and does not actuate treatment hardware.

## Audiences and first use

- Domestic users need approachable current water readings, purification history and filter maintenance once those records exist.
- Industrial operators need multi-device monitoring, sensor history, operational alerts and, after validated project models exist, clearly qualified model outputs.
- Both audiences use the same authentication and server authorization boundary. Choosing a usage type affects presentation preferences only and never grants a role.

After first successful login, users choose Domestic or Industrial, set up a site, and choose an ESP32 connection path or clearly labelled simulation mode. Domestic onboarding creates a domestic site and grants the user `owner` within that site only. Industrial onboarding submits a request for system-administrator review; approval creates the industrial site and scoped owner membership. No onboarding choice grants a global administrator role. Returning users skip onboarding when their preference says setup is complete.

## Behavior and safety boundaries

- Public registration creates a user without global or site roles. Domestic users can provision a site through the restricted self-service endpoint; industrial requests require administrator review.
- Site owners can manage only operator/viewer memberships on their owned site. Device provisioning and data access remain site-scoped and server-authorized.
- Onboarding preferences describe presentation and connection mode; they do not themselves create readings, devices, or permissions.
- If a site has no observations or no access, show an explicit empty/permission state. Do not display made-up readings, chart histories, predictions, water-quality scores, filter health, or hardware state.
- Simulation mode labels submitted data provenance. It does not seed or fabricate observations.
- Prediction status stays `model_unavailable` until the ML module provides a validated trained artifact.
- Treatment views store history only. No pump, UV, dosing, valve, or other actuator control is available.

## Visual reference

The approved dashboard reference is `docs/design-references/approved-dashboard-reference.png`. The logo mark is cropped from the screenshot at `docs/design-references/approved-logo-mark.png`. Match its deep teal navigation, glacier/pearl workspace, editorial Cormorant Garamond heading, Inter interface typography, water imagery and restrained accent color. The values in the screenshot are illustrative and must not be used as live application content. Avoid its incidental leaf due to the user's explicit visual constraint.

## Open product decisions

- Industry type, regulatory jurisdiction, retention needs, notification channels and deployment context.
- Target ML labels, prediction horizon, data sources and approved use of outputs.
- Hardware models, calibration workflow, operational safety rules, and whether any future actuator use is appropriate.
