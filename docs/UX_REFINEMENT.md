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
