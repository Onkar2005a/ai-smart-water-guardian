# Design system contract

## Product surface and visual direction

**Mode:** Operate dashboard. Users need to scan facility status, inspect readings/trends, and understand freshness and model provenance quickly.

Follow the approved reference when provided: premium glacier-blue and pearl-white surfaces, deep teal navigation, refined typography, and restrained water-inspired cues. The reference image was not available in the inspected workspace, so its exact layout, colors, typefaces, spacing, and component treatment remain to be confirmed before implementation.

Avoid generic dashboard templates, gratuitous gradients/glass panels, excessive rounded cards, and decorative motion that competes with status data. Use clear hierarchy, intentional whitespace, aligned data tables/charts, and purposeful color semantics. Keep measured observations visually distinct from forecasts, classifications, stale data, and quality flags.

## Proposed token direction (subject to reference)

Use semantic CSS variables rather than hard-coded component colors. Palette names are roles, not final hex values: `glacier-50..900`, `pearl-50..900`, `teal-700..950`, `info`, `success`, `caution`, `critical`, and `neutral`. Choose contrast-compliant values after reference inspection and verify normal text, large text, controls, focus indicators, and chart series against WCAG 2.2 AA targets.

Typography should use a highly legible UI sans-serif for navigation/body and tabular numerals for measurements; final family/scale should follow the reference and browser availability. Reserve condensed or display styles for rare headings only.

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

Attach or locate the approved dashboard image before UI build. Record reference source, final semantic tokens, type scale, density, responsive behavior, and any deliberate deviations here before implementing screens.

