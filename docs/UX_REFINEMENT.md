# Customer experience review · 8.1

## Phases C–E · Final software review · 15 December 2026

### Customer journeys

- Register, select a household or industrial site and set up a monitor now or later. Both choices use hardware provisioning. Deferring setup sends no telemetry. Domestic ownership is limited to the new site. Industrial requests require explicit approval. The account menu contains profile, appearance, unread count and site management.
- Check Home first. Water Quality lists five parameters with units and descriptions, flags outdated times and separates charts by device and sensor slot. Missing values remain gaps. The detail table covers the latest 500 matching batches. History provides 24-hour, seven-day and 30-day windows, recent events and hardware summary CSV export. Event lists retain API limits and can omit earlier records in busy periods.
- Enter actual local dates for historical treatment and filter events. The equipment diagram remains static because live actuation is unavailable. Smart Insights uses status and measured reference checks. Forecasts await validation. No potability determination.
- Register a monitor in My Devices, save its one-time credential and configure installed sensors. Registration alone cannot establish connectivity. Notifications separate private read status from resolving an operational alert.

### Technical boundary

The account menu exposes Administration only to global administrators. Server enforcement protects catalog details, treatment profiles, lab sessions, transitions and industrial approvals. Customers retain site-scoped monitoring and operational records. Site type never grants an administrative role. Technical views include research results, provenance, restrictions, simulation, device metadata and ordered treatment audits. General SQL audit logs remain protected by existing runtime permissions.

The browser review exposed stale site names after switching accounts. The server refused data access. The fix remounts the query provider on identity changes and clears the previous cache and selected site. Switching from an administrator with two sites to a single-site industrial owner showed only the owner’s site. A direct visit to /technical redirected Home.

### Verification

| Check | Result |
| --- | --- |
| Python, ML and live SQL Server | 80 passed with AIWG_RUN_DB_INTEGRATION=1, including existing local worktree tests. Two deprecation warnings concern TestClient/httpx and the HTTP 422 constant. |
| Frontend | 24 tests in eight files passed. TypeScript, ESLint and Vite production build passed. |
| Performance | Previous shared workspace chunk 527.36 kB. Final workspace 57.07 kB, chart code 404.53 kB, entry 494.77 kB (159.30 kB gzip). Research and chart modules load on demand. No chunk warning or threshold change. These are build sizes only. |
| Responsive review | Browser checks at 360, 390, 768, 1024, 1440 and 1920 CSS pixels across authentication, setup, customer pages and technical sections. No horizontal page overflow in the final sampled states. Research chart resizing was contained and retested. |
| Accessibility | Keyboard drawer and Escape focus, account disclosure, labeled forms, light and dark rendering, mobile shortcuts and chart tables. Reduced-motion branches reviewed in code. Offline announcement and recovery covered by component test. No formal screen-reader audit, OS motion emulation or WCAG certification. |
| Live browser checks | Disposable SQL Server database at f8014a7d2001 using the runtime identity. Registration, login, both onboarding paths, offline device registration, sensor configuration, filters, service and cycle form cancellation, preferences, profile save, logout, restoration, owner denial, administrator approval, industrial access, research, simulation and audit. Test database and credentials removed. |

One disconnected registration, one sensor definition and one completed Milestone 8 simulation produced eight audited transitions. SQL counts confirmed zero measurements, purification cycles, device commands and predictions. The browser review uncovered an ambiguous SQL sensor join and a mismatched WebSocket origin. The corrected query specifies the catalog join. The WebSocket follows the configured API origin unless overridden. The shared auth limit remains unchanged.

Local review output stays outside Git. Open docs/reviews/ux81/final/index.html or extract docs/reviews/ux81/Water-Guardian-8.1-review.zip. The 44 viewport captures cover 22 views and states.

### Limits

No hardware was available. Testing cannot verify calibration, live readings, treatment performance or real-world trends and alerts. Empty export handling was verified. Populated exports, every destructive interaction and every data and role combination were not exercised in the browser. Restricted CWC models remain inactive.

The local database was already on f9024a7d2003. No schema or grant changes were applied to that database here. Earlier virtual-device frontend work remains in a named Git stash. Uncommitted device, database, hardware and test files remain in the working tree. The only committed monitoring.py change fixes the existing sensor filter join. The local preview disables the virtual worker, excludes virtual routes at launch and keeps experimental ML off. A normal launch of the unfinished worktree can include those routers again. Use a clean 8.1 checkout and matching development schema for independent review. Await final approval before Milestone 9.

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
