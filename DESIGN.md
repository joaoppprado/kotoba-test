---
name: Kotoba
description: A calm study route map that makes the next useful step easy to see.
colors:
  paper: "#111417"
  paper-light: "#f4efe4"
  surface: "#191d21"
  surface-light: "#fdfaf2"
  surface-raised: "#22272c"
  surface-raised-light: "#ebe4d4"
  ink: "#f0ebe1"
  ink-light: "#20242a"
  muted: "#a7aeab"
  muted-light: "#5b6266"
  line: "#30363b"
  line-light: "#dbd2c0"
  accent: "#e57a62"
  accent-light: "#a83a2a"
  accent-soft: "#33201c"
  accent-soft-light: "#f2ddd5"
  accent-contrast: "#1c110d"
  accent-contrast-light: "#fff9f1"
  route-muted: "#7a7164"
  route-muted-light: "#8f8067"
  warning: "#e0b25c"
  warning-light: "#7d5a00"
  danger: "#ef9581"
  danger-light: "#983225"
  known: "#8fc9a6"
  known-light: "#3a6b4e"
  unknown: "#ef9581"
  unknown-light: "#983225"
  ignored: "#8b9390"
  ignored-light: "#6e7578"
typography:
  body:
    fontFamily: '"Segoe UI", system-ui, sans-serif'
    fontSize: "1rem"
    lineHeight: 1.55
  headline:
    fontFamily: '"Shippori Mincho", "Yu Mincho", "Hiragino Mincho ProN", "Noto Serif JP", serif'
    fontSize: "2.25rem"
    fontWeight: 600
    lineHeight: 1.12
    letterSpacing: "-0.02em"
  japanese:
    fontFamily: '"Yu Gothic UI", "Hiragino Sans", Meiryo, "Noto Sans JP", sans-serif'
rounded:
  control: "0.75rem"
  panel: "1.25rem"
  material: "1.125rem"
  pill: "9999px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-contrast}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "0.625rem 1rem"
    height: "2.75rem"
  button-quiet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "0.625rem 1rem"
    height: "2.75rem"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "0.625rem 0.75rem"
    height: "2.75rem"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    padding: "0.625rem 0.75rem"
    height: "2.75rem"
  nav-link-active:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.accent-contrast}"
    rounded: "{rounded.pill}"
    padding: "0.5rem 0.875rem"
    height: "2.75rem"
  chip:
    textColor: "{colors.known}"
    rounded: "{rounded.pill}"
    padding: "0.125rem 0.625rem"
    height: "1.75rem"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
  card-material:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.material}"
---

# Design System: Kotoba

## Overview

**Creative North Star: "Study Route Map"**

Kotoba takes its visual cue from Japanese public-transport wayfinding and from the material language of ink and paper: warm washi in the light theme, sumi-black surfaces in the dark one, and a single vermilion accent that behaves like a torii gate or a hanko seal. A thin route line with individually named stops is the signature graphic: it makes useful next steps visible without turning them into a required sequence.

The interface is a quiet, readable daily tool. Dark mode is the default and light mode is supported with the same semantic roles. Mincho headings give the product an editorial, Japanese-print voice; the body and every control stay in a familiar system sans. Generous readable text, standard web navigation, and restrained 1px borders keep attention on study choices rather than decoration. Product behavior remains local and private; this visual documentation does not change it.

**Key Characteristics:**
- Sumi and washi surfaces with one vermilion accent and a matcha "known" signal.
- A route line with labeled stops as the recurring wayfinding signature.
- Mincho display headings over a legible system-sans UI.
- Dark by default, with a warm and equally legible light theme.
- Flat panels, thin borders, no decorative shadows.

## Colors

The default dark palette is sumi ink: near-black warm charcoal surfaces with ivory text. The light palette is washi paper: warm off-white surfaces with sumi text. Both share the same vermilion accent, the same matcha known state, and the same semantic roles.

### Primary
- **Vermilion Seal** (`accent` in dark, `accent-light` in light): The single saturated accent. Active navigation, primary actions, current route stop, progress fill, and the brand mark.
- **Seal Soft** (`accent-soft`): Selected navigation, checked filter pills, and quiet emphasis behind the active state.
- **Seal Contrast** (`accent-contrast`): Text and marks placed on the solid vermilion action color.

### Neutral
- **Sumi Canvas** (`paper`): The default dark page canvas.
- **Washi Canvas** (`paper-light`): The light page canvas.
- **Charcoal Panel** (`surface`): Dark header, panels, cards, and fields.
- **Warm Paper Panel** (`surface-light`): Light header, panels, cards, and fields.
- **Raised Ink** (`surface-raised`): Hovered or raised dark surfaces and unavailable-thumbnail areas.
- **Aged Paper** (`surface-raised-light`): Hovered or raised light surfaces.
- **Ivory Ink** (`ink`): Primary text in the dark theme.
- **Sumi Text** (`ink-light`): Primary text in the light theme.
- **Quiet Gray** (`muted`): Supporting text, metadata, and quiet links.
- **Hairline** (`line`): Borders, separators, and the inactive route connector.
- **Route Stone** (`route-muted`): Inactive route and connection markers.

### Semantic
- **Attention Ochre** (`warning`): Warnings and attention states.
- **Error Vermilion** (`danger`): Errors and destructive information.
- **Matcha Known** (`known`): Known vocabulary and positive coverage.
- **New Vermilion** (`unknown`): New vocabulary, kept distinct from known content.
- **Ignored Slate** (`ignored`): Ignored vocabulary and secondary states.

**The Labeled Signal Rule.** Never make route state or study status depend on color alone; pair color with a label, shape, or explicit text.

**The One Accent Rule.** Vermilion is the only saturated accent. Matcha appears only for the "known" state, and ochre only for attention. Do not introduce a second decorative hue.

## Typography

**Display Font:** `"Shippori Mincho", "Yu Mincho", "Hiragino Mincho ProN", "Noto Serif JP", serif` for page and section headings.
**Body Font:** `"Segoe UI", system-ui, sans-serif`.
**Japanese Font:** `"Yu Gothic UI", "Hiragino Sans", Meiryo, "Noto Sans JP", sans-serif`.

**Character:** Mincho carries the Japanese print and signage voice at heading sizes; the system sans keeps controls, data, and long reading text plain and legible. Hierarchy comes from size, weight, and spacing, never from a gradient or a decorative face.

### Hierarchy
- **Headline** (weight 600, 2.25rem, line-height 1.12): Page titles; at the narrow breakpoint the page title reduces to 2rem.
- **Title** (weight 600, 1.5rem): Section headings and the route-map heading.
- **Panel title** (weight 600, 1.25–1.375rem): Settings panels, history, charts, and analysis sections.
- **Body** (1rem, line-height 1.55): Main explanatory text; page introductions are capped at 65ch.
- **Label** (0.875–0.9375rem): Control labels, navigation, metadata, and compact status text.
- **Micro** (0.75–0.8125rem): Footnotes, counters, and legal text.
- **Japanese reading text**: Japanese fallback stack; long passages use a 2–2.1 line-height.

Exact sizes live in `app.css`; the ranges above describe intent. When the two disagree, the stylesheet wins until the ramp is deliberately revised.

## Layout

Pages use a centered content column capped at 76rem; the analysis surface can reach 80rem, and material detail is capped at 60rem. The main wrapper keeps 1rem side gutters and 2.5rem/4rem vertical padding, tightening on narrow screens.

The header keeps brand, primary navigation, and connection status together. At 760px and below it wraps, the connection summary is hidden, and navigation fills the row. The Today surface stacks the route map vertically on narrow screens; its panels sit side by side from 900px. Settings uses a sticky 13rem index beside the panels from 1024px, and a wrapping pill index below that. Analysis uses a main column plus a 20rem history rail from 1024px. Material cards flow in 1, 2, or 3 columns. Text stays readable rather than shrinking to fit; do not introduce a denser data-grid aesthetic.

## Elevation & Depth

The system is flat: panel depth comes from borders and surface/background shifts, and the only lift outside the modal is a 2px translate on material-card hover. The one exception is the registration modal (`dialog`), which uses a soft two-layer shadow and a 2px blurred, darkened backdrop to separate it from the page. Do not add ambient or floating-card shadows anywhere else.

## Shapes

Controls use 0.75rem corners; study, analysis, and settings panels use 1.25rem; material cards use 1.125rem. Navigation, chips, segmented controls, filter pills, and pagers are pill-shaped. Route stops are circular markers connected by a 3px line; thumbnails are 16:9. Borders are thin and low-contrast, with a dashed outline reserved for empty states. Avoid ornamental clipping or extra geometric framing. Exact radii live in `app.css`; the values above name the dominant shapes, and small controls may use tighter corners.

## Components

Components stay recognizable as standard web controls. Their identity comes from consistent color roles, the route motif, and labeled progress, not from unfamiliar interaction patterns.

### Buttons
- **Shape:** 0.75rem corners; all buttons have a 2.75rem minimum height.
- **Primary:** Solid vermilion with contrasting text; 0.625rem by 1rem padding. Used for the main action in a block.
- **Hover / Focus:** Primary hover mixes the accent with ink. Keyboard focus uses a 3px accent outline with a 3px offset; active buttons move down 1px. Disabled buttons keep their shape and reduce opacity.
- **Quiet / Ghost:** Quiet uses a surface fill and a line border; ghost is transparent with muted text until hover.

### Chips
- **Style:** Compact pill with a text label. Known/ideal, hard/new, easy, and unavailable states use their semantic role and a tinted surface.
- **State:** Selected feedback choices and checked filter pills use an accent border and a soft accent fill. Never remove the human-readable status label.

### Cards / Containers
- **Corner Style:** Material cards 1.125rem; panels 1.25rem.
- **Background:** Surface over the page canvas, with a 1px line border.
- **Shadow Strategy:** None for panels and cards; the registration modal is the only shadowed surface. See Elevation & Depth.
- **Border:** Material-card hover shifts the border toward vermilion and lifts 2px.
- **Internal Padding:** Panels 1.25–1.5rem; material-card content 1rem.

### Inputs / Fields
- **Style:** Full-width field with surface fill, 1px line border, 0.75rem corners, and 0.625rem by 0.75rem padding; minimum height 2.75rem.
- **Focus:** Accent border plus a 3px mixed-accent outline with a 1px offset; other controls use the global 3px accent outline at 3px offset.
- **Error / Disabled:** Errors use the danger role with explanatory text. Disabled buttons are dimmed.

### Navigation
Primary navigation is a horizontal set of familiar links. Links are muted at rest; the active item is a solid vermilion pill with contrasting text and a stop marker. At the narrow breakpoint the nav wraps below the brand. Settings adds a sticky section index: a vertical list on desktop, wrapping pills on mobile.

### Study Route Map
Four independent, named stops connect along a 3px line on desktop and a vertical line on narrow screens. The line draws in once on load and the stops settle in sequence. All stops share the same weight; every stop keeps a textual title and detail. The line communicates available paths, not a mandatory order or a current position.

### Settings Panel
A bordered 1.25rem panel with a header (title plus short description) and a body of setting rows. Each row pairs a title and explanation with its control, separated by 1px lines. Sub-blocks use the same rhythm for lists, forms, and disclosures. This is the standard container for configuration surfaces.

### Disclosure and Word Pager
`<details>` summaries use a plain text title with a small rotating chevron, never the browser's default triangle. Long word lists are paged in groups of five with previous/next pills and a tabular "1–5 de 200 · página 1 de 40" status; the ends are disabled rather than hidden.

## Do's and Don'ts

### Do:
- **Do** keep the route line and labeled stops as the recognizable wayfinding signature.
- **Do** keep vermilion as the single saturated accent, with matcha reserved for known vocabulary.
- **Do** preserve dark as the default and keep the supported washi light theme legible with the same semantic roles.
- **Do** keep familiar navigation and form behavior, visible keyboard focus, and status labels alongside color.
- **Do** use the Japanese fallback stack for Japanese content and preserve the route's named, independent choices.
- **Do** use the standard settings panel and disclosure patterns for new configuration surfaces.

### Don't:
- **Don't** turn the map into a required sequence, streak pressure, or a progress gate.
- **Don't** add technical density or excessive decoration, including decorative transit diagrams beyond the implemented route pattern.
- **Don't** add shadows outside the registration modal, gradients, glass effects, or UI components that are not established in the rendered system.
- **Don't** use color alone to communicate status or route state.
- **Don't** introduce a second saturated accent or use the vermilion as a purely decorative fill.
