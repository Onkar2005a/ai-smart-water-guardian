# Design system contract

## Product surface and visual direction

**Mode:** Operate dashboard. Users need to scan facility status, inspect readings/trends, and understand freshness and model provenance quickly.

Follow the approved reference at `docs/design-references/approved-dashboard-reference.png`: premium glacier-blue and pearl-white surfaces, a deep teal navigation rail, refined editorial heading, top search/profile bar, generous monitoring workspace, restrained water-inspired imagery and subtle champagne-gold detail. Preserve the image's left navigation / upper hero / reading strip / trend region / operational summaries composition as the future dashboard layout. Treat numeric examples in the reference as visual-only; never reproduce them as application readings or claims.

Avoid generic dashboard templates, gratuitous gradients/glass panels, excessive rounded cards, and decorative motion that competes with status data. Use clear hierarchy, intentional whitespace, aligned data tables/charts, and purposeful color semantics. Keep measured observations visually distinct from forecasts, classifications, stale data, and quality flags.

## Proposed token direction (subject to reference)

Use semantic CSS variables rather than hard-coded component colors. Palette roles: `glacier-50..900`, `pearl-50..900`, `teal-700..950`, restrained `champagne`, `info`, `success`, `caution`, `critical`, and `neutral`. The approved reference is the visual authority; use contrast-compliant tints for text and controls and verify normal text, large text, focus indicators, and chart series against WCAG 2.2 AA targets.

Use Inter for interface typography and Cormorant Garamond for selected editorial headings, as specified by the user. Use tabular numerals for measurements. Keep body copy readable and reserve the display serif for rare headings.

## Responsive and interaction requirements

- Desktop: persistent deep-teal navigation rail/sidebar and wide monitoring workspace.
- Tablet/mobile: collapsible navigation with labeled trigger, reflowed summary and chart regions, horizontally scrollable or intentionally stacked data tables, and no clipped controls.
- Accessible names, landmarks, heading order, keyboard navigation, visible focus, sufficient contrast, and non-color status cues/icons + text.
- Support reduced motion. Animate state changes with brief, purposeful transitions; avoid continuously moving charts/decoration that impairs monitoring.
- Provide explicit loading, empty, stale, disconnected, permission-denied, partial-data, and error states.
- Show units, timestamps, data freshness, and observed-vs-predicted provenance adjacent to values. Never imply a safety finding from color alone.

## Motion and feedback

Use Framer Motion only for purposeful transitions (navigation drawer, panel reveal, status acknowledgment) and honor `prefers-reduced-motion`. Provide hover, pressed, focus, and disabled states without relying on hover as the only cue. WebSocket reconnect state must remain understandable without animation.

## Reference and approval gate

The user supplied the approved dashboard image; it is preserved at `docs/design-references/approved-dashboard-reference.png`. `approved-logo-mark.png` is an exact crop of the mark shown there. The reference is the approved visual direction for the foundation and subsequent dashboard. Responsive behavior: persistent sidebar and wide content at desktop; compact/collapsible navigation on smaller screens; stack content at mobile widths with no horizontal overflow. The login and first-run onboarding are new supporting screens and should use the same palette, type and photographic water cues without inventing dashboard data. Do not introduce trees or leaves. The approved reference contains example values and an incidental leaf; neither is to be reproduced as product data or visual content.

## Foundation implementation decisions

- Semantic tokens are defined in `frontend/src/styles/tokens.css`; light and dark themes use the same roles and accessible contrast.
- Interface font: Inter. Editorial font: Cormorant Garamond. Font files are self-hosted by frontend dependencies.
- Sidebar width and placement follow the approved desktop image; tablet/mobile use an accessible animated drawer and explicit menu trigger.
- Empty, loading, error, no-site-access, unavailable-model, and simulated-mode states must describe actual API/client state. Simulation mode is a provenance label, never a seed-data switch.
- All animation uses reduced-motion-aware Framer Motion variants. Core layout/navigation remains usable without motion.

## Milestone 4 application surface

- The Overview now follows the reference composition: deep-teal navigation, pearl/glacier water hero, five reading summaries, a selectable historical sensor chart, device/alert snapshot, prediction and treatment summaries, filter maintenance and recent alerts. Displayed values and chart points come only from the active site's API records.
- Domestic and industrial sites share the approved visual system. Industrial sites use operations-specific headings and a device/model status panel; the model state comes from the inference API, and anomaly detection remains explicitly unavailable until an anomaly-specific validated artifact exists.
- The authenticated update badge describes WebSocket update-channel state, never sensor/device presence. Per-reading source tags distinguish hardware, simulated, imported, and manual observations. Missing values, no-history states, and unavailable predictions remain explicit.
- Responsive browser review at 360, 390, 768, 1024, 1440, and 1920 CSS pixels found no horizontal document overflow. A 7px mobile topbar overflow detected at 390px was fixed by constraining and truncating the active-site selector; the drawer remains keyboard accessible.
- Login, registration, onboarding, and desktop/mobile dashboard captures were shown during browser review. Captures are not versioned in the repository; the two approved reference images remain in `docs/design-references/`.

## Customer shell and Home · 8.1 visual review

Lead with one status, its consequence and a single action over the existing water image. Keep device, treatment and service links together. Use readable measurement rows with plain-language descriptions, units and a visible missing state. Preserve the original mark, deep teal navigation, pearl surfaces, Inter controls and Cormorant Garamond headline. Use restrained value transitions and respect reduced motion.

Below 1024 px use the drawer. At phone sizes provide Home, Water Quality, Purification and More at the bottom. Restore keyboard focus to the opener. Keep site selection, notifications and profile accessible. Industrial sites emphasize coverage, operational alerts and service history. Use membership for actions and site type for presentation.

## Customer journeys · Phases C–E

Reuse the water photograph, Cormorant Garamond page titles and Inter form labels. A short heading explains each task. On phones the period selector moves below the description. Measurement rows pair a plain-language definition with units and time. Use a table alternative for plotted points, preserve gaps and keep each device and sensor slot separate.

Use a static three-stage diagram for equipment records while live treatment status is unavailable. Avoid animation that suggests water is flowing. Use the existing reduced-motion path for transitions and chart updates. Limit research metrics, decision states and simulations to Administration. Use the same visual hierarchy for domestic and industrial screens with context-specific operating text.
