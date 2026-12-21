---
name: "SmartLabel Industrial"
description: "Clean, high-clarity light-mode industrial desktop design system for SmartLabel thermal sticker printing."
---

# SmartLabel Industrial Design System

## Overview

SmartLabel Industrial is built for factory floor operators and technical administrators working side by side on Windows desktop workstations. The visual language prioritizes immediate scanability, large tactile targets, and calm neutral surfaces so an inexperienced worker can look up a Plan Number, verify a 100 × 60 mm sticker preview, and print within 30 seconds without training.

- **Brand Personality:** Calm, dependable, industrial-precision.
- **Target Audience:** Shop-floor operators (large clear controls, zero jargon) and production administrators (structured configuration, clean separation of basic vs. advanced settings).
- **Design Style:** Modern Minimal Industrial — neutral light surfaces, crisp 1px borders, restrained single cobalt accent, and clear status indicators that pair icons/labels with color.

## Colors

The palette uses a restrained cobalt primary (`#0037B0` / `#1D4ED8`) on crisp neutral light surfaces (`#FAF8FF` / `#FFFFFF`), keeping the 100 × 60 mm sticker preview as the unmistakable visual focal point.

- **Primary:** Reserved for primary actions (Print Stickers, Search Product, Save Changes) and active navigation states.
- **Surface Hierarchy:** App canvas (`surface-container-low` `#F3F2FE`), elevated cards (`surface-container-lowest` `#FFFFFF`), and subtle inset panels (`surface-container` `#EDEDF9`).
- **Status Colors:** Semantic green (`success`), amber (`warning`), and red (`error`) are always paired with clear text labels and icons.

```yaml
colors:
  success: "#15803D"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#14532D"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  light:
    primary: "#0037B0"
    on-primary: "#FFFFFF"
    primary-container: "#1D4ED8"
    on-primary-container: "#FFFFFF"
    secondary: "#4D5B94"
    on-secondary: "#FFFFFF"
    secondary-container: "#DCE1FF"
    on-secondary-container: "#1D2C63"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F4F6F9"
    on-background: "#1A1B23"
    surface: "#FFFFFF"
    surface-dim: "#E2E8F0"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F8FAFC"
    surface-container: "#F1F5F9"
    surface-container-high: "#E2E8F0"
    surface-container-highest: "#CBD5E1"
    on-surface: "#1A1B23"
    surface-variant: "#E2E8F0"
    on-surface-variant: "#434655"
    outline: "#747686"
    outline-variant: "#CBD5E1"
```

## Typography

Typography pairs **Archivo** for clear section titles and step headers with **Lato** for comfortable, high-legibility body labels and **Spline Sans Mono** for Plan Numbers, Sticker Codes, and TSPL diagnostics. Minimum body size is 13px; operator inputs and primary buttons use 15px–18px for effortless reading at arm's length.

```yaml
typography:
  display-sm:
    fontFamily: "Archivo"
    fontSize: "22px"
    fontWeight: 700
    lineHeight: "28px"
    letterSpacing: "-0.01em"
  headline-md:
    fontFamily: "Archivo"
    fontSize: "18px"
    fontWeight: 700
    lineHeight: "24px"
    letterSpacing: "-0.01em"
  title-md:
    fontFamily: "Archivo"
    fontSize: "15px"
    fontWeight: 700
    lineHeight: "20px"
    letterSpacing: "0em"
  body-lg:
    fontFamily: "Lato"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: "22px"
    letterSpacing: "0em"
  body-md:
    fontFamily: "Lato"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: "19px"
    letterSpacing: "0em"
  label-lg:
    fontFamily: "Lato"
    fontSize: "14px"
    fontWeight: 700
    lineHeight: "18px"
    letterSpacing: "0.01em"
  label-sm:
    fontFamily: "Lato"
    fontSize: "11px"
    fontWeight: 700
    lineHeight: "15px"
    letterSpacing: "0.04em"
  mono-md:
    fontFamily: "Spline Sans Mono"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: "20px"
    letterSpacing: "0.02em"
```

## Spacing & Layout

Generous padding inside cards (`16px`–`20px`) and consistent `16px`–`20px` gaps between panels prevent visual crowding on 1366 × 768 and 1920 × 1080 monitors.

```yaml
spacing:
  card-pad: "16px"
  section-gap: "16px"
  control-gap: "10px"
  shell-pad: "20px"
```

## Shape & Elevation

Subtle rounded corners (`8px` for inputs/buttons, `12px` for cards) and crisp `1px` borders replace heavy drop shadows. No glassmorphism, no decorative gradients.

```yaml
rounded:
  control: "8px"
  card: "12px"
  pill: "9999px"
```

## Motion

Motion is restrained and instantaneous (`120ms` ease-out) for hover and focus states only, with zero decorative animations.

```yaml
motion:
  fast:
    duration: "120ms"
    delay: "0ms"
    timingFunction: "cubic-bezier(0.2, 0, 0, 1)"
```

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`

## Do's and Don'ts

- **Do** keep operator screens free of technical jargon ("Enter Plan Number", "Search Product", "Number of Stickers", "Print 10 Stickers").
- **Do** pair every status color with an icon and clear text label.
- **Do** maintain exact 100 × 60 mm (5:3) aspect ratio for the sticker preview at every window size.
- **Don't** use glassmorphism, heavy gradients, or decorative animations.
- **Don't** expose Excel column letters, Python errors, or raw TSPL commands to operators.
