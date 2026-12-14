# Customer experience review · 8.1

## Phase A · Audit and plan

The main task is to check the selected site's water and decide what to do next. The audit used the running React application, FastAPI and SQL Server. A disposable account completed domestic registration and setup. Desktop and mobile route inspection included all signed-in destinations, the existing virtual lab, sign-in, registration and onboarding. No devices were paired.

| Area | Observed friction | Decision |
| --- | --- | --- |
| Home | A connected update channel appeared alongside zero devices. Five waiting badges, an empty plot, three alert summaries and model availability competed for attention. | Lead with device and measurement state, one next step and a compact system summary. Remove the Home chart and research requests. |
| Navigation | Nine destinations, an engineering source selector and separate account controls displaced frequent tasks. The offscreen drawer remained in the accessibility tree. | Six destinations, bell, account disclosure and mobile shortcuts. Keep route paths. |
| Sign-in and setup | Registration described admin-only access despite domestic self-service. Repeated hard reloads reached the shared authentication rate limit and an unhelpful error. Time zone and bootstrap wording require technical knowledge. | Phase C should clarify errors and approvals. Preserve the rate limit. |
| Monitoring and reports | Quality flags and unit codes need explanations. Empty charts and repeated provenance text take space. | Phase C should move detail behind clear labels and add guided date selection. |
| Purification and insights | Simulation actions, session transitions, algorithm comparison and registry appear before everyday advice. | Keep the existing implementations until Phases C and D. Separate privileged workflows with server checks before customer release. |
| Devices | Registration requests firmware details before a customer knows what to prepare. | Give setup guidance on Home now. Defer the full pairing journey. |
| Alerts and settings | Notifications use record identifiers. Membership, profile and security share a long page. | Link through the bell and account menu now. Reorganize content after approval. |

Technical audit scores are provisional design judgments out of four. Accessibility 2 (drawer focus and small controls), responsiveness 3 (page widths held in the reviewed domestic states), theming 3 (shared tokens with some fixed colors), performance 2 (Home fetched chart history and prediction data for empty sites), usability 2 (repeated information and engineering terms). These checks do not establish WCAG conformance.

## Journeys and scope

A homeowner creates a home, sees whether a monitor is present, checks setup requirements and opens My Devices. Returning customers see the selected site's current state and can open Water Quality for detail. An industrial operator waits for authorized membership, selects a site, checks reporting coverage and alerts, then reviews treatment and service records. A viewer can inspect status without setup authority. Site type changes wording and emphasis only.

Phase B reuses AppShell, Brand, NavLink, page transitions, existing UI primitives, site selection, server roles, TanStack Query and authenticated update invalidation. Preserve the logo, water photograph, type and palette. Use responsive rows for measurements and separate connection from treatment. Stop for visual approval before remaining pages, research separation or release verification.

## Phase B · Review build

AppShell and OverviewPage now present six existing destinations, a site selector, notification bell, profile disclosure, setup dialog and focused Home. Mobile shortcuts open the full menu with More. Escape returns focus to the opener. Customer styles reuse the water photograph, typography and theme tokens. No new dependencies.

Home prioritizes open alerts, missing equipment, disconnection, missing or stale readings, measured exceptions and sensor issues. A day-old sample is treated as historical for display. This provisional freshness rule needs review against actual sampling intervals. Only a single same-site hardware batch can supply values. A connected update channel cannot establish equipment presence. The industrial view adds device coverage, alert count and process-specific guidance. The viewer is directed to an operator. Recorded service and treatment dates do not establish live treatment, remaining filter life or drinking-water safety.

### Verification and limits

- Browser review covered domestic onboarding, site switching to an industrial viewer, setup guidance, menus, keyboard dismissal, mobile theme switching, logout and returning sign-in. Domestic widths of 360, 390, 768, 1024, 1440 and 1920 px had no horizontal page overflow. Local captures in docs/reviews/ux81 are excluded from Git. The disposable review account and both empty sites were removed after testing. Audit records remain.
- 17 Vitest tests passed. New coverage includes navigation, mobile focus, viewer guidance, missing equipment, error recovery, simulated input exclusion and alert priority. Home skips model requests. Existing suites cover unavailable models, restricted inference and site authorization. TypeScript, ESLint and the production build passed. Vite warned about the 527 kB workspace pages chunk.
- Python regression run including ML and live SQL Server integration passed 79 tests with two warnings. Runtime checks returned zero for sysadmin, db_owner, CREATE TABLE and DELETE on water_readings. No schema, runtime grants, API implementation, safety policy or model changes in this phase.
- The local preview used existing unfinished virtual-device backend files and database revision f9024a7d2003 with the virtual controller disabled. That work is outside these commits. Customer summary, notifications, alerts and aggregate reports request hardware scope. Home also checks batch provenance locally. Detailed batch history retains source labels. The older Milestone 8 API can ignore source filters. Confirm server-side aggregate isolation before using mixed-source sites on another checkout.
- No physical monitor was available. Empty states are real. Review of populated hardware states, full workflow testing, customer copy on secondary pages and separation of advanced tools inside existing destinations remain pending. No research destination was added. Do not interpret hidden navigation as authorization.
