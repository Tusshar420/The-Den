# The Den: design system

Written 2026-10-25 from the live 2.x design (`static/den/DenHome.dc.html`, `DenAnalytics.dc.html`,
`DenSettings.dc.html`, `crash.html`). This file is the shared "look" for every new screen. Screen
specs live in their own files (for the shareable edition: `docs/DESIGN_SHAREABLE.md`).

Rule of thumb: **copy what the dashboard already does.** Nothing here is new. It just writes down
the values the live pages use, so new screens match without guessing.

---

## 1. Colours

### Surfaces (dark theme, the default)

| Token | Value | Used for |
|---|---|---|
| `bg` | `#05080C` | Page background (dashboard) |
| `bg-plain` | `#0A0E13` | Background of standalone pages (crash page, sign-up, admin) |
| `glow-coral` | `radial-gradient(circle, rgba(255,123,92,0.22), transparent 65%)` | Top-left glow, 720px, blurred 20px |
| `glow-teal` | `radial-gradient(circle, rgba(69,224,200,0.12), transparent 65%)` | Right glow, 680px |
| `glow-violet` | `radial-gradient(circle, rgba(165,139,255,0.14), transparent 65%)` | Bottom glow, 640px |
| `card` | `rgba(20,28,38,0.45)` + border `1px solid rgba(255,255,255,0.06)` | Big panels |
| `card-solid` | `rgba(20,28,38,0.5)` | Tiles, segmented controls |
| `glass` | `rgba(20,28,38,0.7)` + `backdrop-filter: blur(14px)` | Floating bars, drawers |
| `well` | `rgba(6,9,13,0.5)` + border `rgba(255,255,255,0.1)` | Inside of inputs |
| `hover` | `rgba(255,255,255,0.04)` | Row hover, ghost button hover |
| `line` | `rgba(255,255,255,0.06)` | Dividers, table row lines |
| `scrim` | `rgba(3,5,8,0.55)` + `blur(4px)` | Behind drawers and dialogs |

### Text

| Token | Value | Used for |
|---|---|---|
| `text` | `#E8EEF3` | Main text, titles |
| `text-2` | `#C2CDD8` | Body copy on standalone pages |
| `text-3` | `#93A1B0` | Secondary text, help lines |
| `text-4` | `#6B7A8A` | Small labels, placeholders, eyebrows |

### Accent and status

| Token | Main | Soft fill | Border | Meaning |
|---|---|---|---|---|
| `coral` (brand) | `#FF7B5C` (hover `#FFA48C`) | `rgba(255,123,92,0.10)` | `rgba(255,123,92,0.35)` | Primary buttons, links, focus |
| `on-coral` | `#1A0A05` | | | Text on coral buttons |
| `teal` (good) | `#45E0C8` | `rgba(69,224,200,0.10)` | `rgba(69,224,200,0.30)` | Success, "active" |
| `amber` (wait) | `#FFB547` | `rgba(255,181,71,0.10)` | `rgba(255,181,71,0.30)` | Warnings, offline, "waiting" |
| `red` (bad) | `#FF8FA2` text on `rgba(255,84,112,0.08)` | | `rgba(255,84,112,0.32)` | Errors, "revoked" |
| `blue` (info) | `#7FB2FF` | `rgba(127,178,255,0.12)` | | Neutral info icons |
| `violet` | `#A58BFF` / `#C9B8FF` | `rgba(165,139,255,0.12)` | | Third chart colour, avatars |

**Light theme.** The Den makes its light theme by flipping the whole page with a CSS filter
(`themeFilter`, images flipped back). New screens inside the Den get it for free and must not add
their own light colours. Standalone pages (admin) are dark only.

---

## 2. Type

- **Main font:** `'Bricolage Grotesque', system-ui, -apple-system, sans-serif` (Google Fonts, weights 400–800).
- **Small labels and numbers:** `'JetBrains Mono', monospace` (400/500/600).
- If the fonts can't load (no internet), the system font takes over. Every screen must still look
  fine that way, which matters for the sign-up "no internet" state.

| Style | Size / weight | Extra | Example |
|---|---|---|---|
| Hero title | 30px / 750 | letter-spacing −0.01em | Crash page, sign-up title |
| Page title | 26px / 800 | letter-spacing −0.02em | "People using The Den" |
| Section title | 18px / 750 | | Empty-state heading |
| Big number | 24px / 800 | letter-spacing −0.02em | Stat tiles |
| Body (standalone) | 15px / 400 | line-height 1.6, `text-2` | Sign-up intro |
| Body | 13.5px / 400 | line-height 1.6, `text-3` | Help text |
| UI text | 13px / 600–650 | | Buttons, table cells |
| Small | 12.5px / 600 | | Small buttons, chips |
| Caption | 11.5px | `text-3` | Under tiles, field help |
| Eyebrow | JetBrains Mono 10px | letter-spacing .12–.14em, upper case, `text-4` | `WELCOME TO THE DEN` |

---

## 3. Spacing and shape

- **Spacing steps:** 4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 32, 48 px. Gaps inside a group: 8–12.
  Between sections: 16. Panel padding: 18 (dashboard) or 28–32 (standalone card).
- **Corners:** pills `999px` · chips `6–8px` · small buttons and inputs `10px` · large buttons `12px` ·
  tiles `16px` · panels `20px` · standalone card `24px`.
- **Heights:** small control 32–34px · normal button or input 38–42px · large (sign-up) 46px.
- **Widths:** dashboard content max 1100px · standalone card max 440px · admin page max 1180px.
- **Shadow:** only on floating things: `0 24px 60px rgba(0,0,0,0.45)`.

---

## 4. Components

| Component | Spec |
|---|---|
| **Primary button** | coral fill, `on-coral` text, 0 border, radius 10–12, weight 700. Hover `#FFA48C`. Disabled: opacity .55, no pointer. Loading: 14px spinner (`denSpin` .8s linear) + "…ing" label, width does not change. |
| **Ghost button** | `rgba(255,255,255,0.05)` fill, border `rgba(255,255,255,0.12)`, `text`, weight 650. |
| **Danger button** | red soft fill + red border + `#FF8FA2` text, weight 600. |
| **Text link button** | no fill, `text-3` 12.5px/650, hover `text`; or coral for "do this" links. |
| **Input** | `well` fill and border, radius 10–12, padding 0 14px, 14–15px text. Focus: border `rgba(255,123,92,0.55)` + ring `0 0 0 3px rgba(255,123,92,0.15)`. Error: border `rgba(255,84,112,0.55)` + ring `rgba(255,84,112,0.12)`, message below in `#FF8FA2` 12.5px. Label above: 12.5px/650 `text-2`, 6px gap. |
| **Banner** | radius 14, padding 12×14, soft fill + border of its status colour, 16px icon at left, text 13px. |
| **Pill / status chip** | radius 999, height 22, padding 0 9, 11.5px/650, 6px dot in the status colour. |
| **Feature chip** | radius 7, height 24, padding 0 8, `rgba(255,255,255,0.05)` fill, 12px/600 name + JetBrains Mono 11px count in `text-4`. |
| **Stat tile** | `card-solid`, radius 16, padding 14, eyebrow label, big number, caption. |
| **Segmented control** | container `card-solid`, radius 13, padding 4, gap 4; option 34px tall radius 9; selected = `rgba(255,255,255,0.08)` + `text`, others `text-3`. |
| **Avatar** | 30px circle, initials 12px/700, colour picked from coral/teal/violet/amber by name. |
| **Skeleton** | `rgba(255,255,255,0.05)` bars, radius 6, `denShimmer` 1.4s. |
| **Mascot** | The octopus SVG from `crash.html`. Use it for welcome and empty screens, 72–120px. |

**Motion.** Panels enter with `denRise` (.4s `cubic-bezier(.2,.7,.3,1)`). Drawers with `denSlideR`.
Everything honours `html.den-nomotion` and `prefers-reduced-motion`.

**Accessibility.** Every input has a real `<label>`. Status changes use `aria-live="polite"`
(errors `assertive`). Focus is always visible (coral ring). Text never goes below 10px, and body
text stays at `text-3` or brighter on dark.
