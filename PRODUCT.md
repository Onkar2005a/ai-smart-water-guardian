# Product brief — AI Smart Water Guardian

## Confirmed product

AI Smart Water Guardian is a domestic and industrial water-quality monitoring and decision-support application. It records observations from configured sensors, displays provenance and data freshness, and is intended to prepare for future predictions using models trained by this project. It does not certify water as safe and does not actuate treatment hardware.

## Audiences and first use

- Domestic users need approachable current water readings, purification history and filter maintenance once those records exist.
- Industrial operators need multi-device monitoring, sensor history, operational alerts and, after validated project models exist, clearly qualified model outputs.
- Both audiences use the same authentication and server authorization boundary. Choosing a usage type affects presentation preferences only and never grants a role.

After first successful login, users choose Domestic or Industrial, enter a site setup draft, and choose actual ESP32 connection or clearly labelled simulation mode. Returning users skip onboarding when their preference says it is complete. The UI checks assigned sites from the backend before showing site data.

## First-milestone constraints

- Public registration creates a user without global roles or site membership.
- Site creation and membership assignment are administrator-only in the current API. Real device provisioning requires authorized site access.
- The frontend may persist an onboarding draft and presentation choice in the signed-in user's preference record. That is not a provisioned site.
- If there are no assigned sites, explain that site access must be provisioned by an administrator. Do not display made-up readings, chart histories, predictions, water-quality scores, or hardware state.
- Simulation mode labels provenance. It does not seed or fabricate observations.
- Prediction status stays `model_unavailable` until the ML module provides a validated trained artifact.
- No automatic pump, UV, dosing, or valve control.

## Visual reference

The approved dashboard reference is `docs/design-references/approved-dashboard-reference.png`. The logo mark is cropped from the screenshot at `docs/design-references/approved-logo-mark.png`. Match its deep teal navigation, glacier/pearl workspace, editorial Cormorant Garamond heading, Inter interface typography, water imagery and restrained accent color. The values in the screenshot are illustrative and must not be used as live application content. Avoid its incidental leaf due to the user's explicit visual constraint.

## Open product decisions

- Site request/approval workflow for users without existing site membership.
- Domain-specific dashboard details beyond the agreed domestic/industrial distinction.
- Industry type, regulatory jurisdiction, retention needs, notification channels and deployment context.
- Target ML labels, prediction horizon, data sources and approved use of outputs.
