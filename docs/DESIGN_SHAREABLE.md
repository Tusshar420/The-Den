# The Den: Shareable Edition, screen designs

Written 2026-10-25. Design only, no logic. Colours, fonts and parts come from `docs/design.md`
(the values the live `/dashboard` already uses). Data and API shapes come from
`docs/SHAREABLE_PLAN.md`.

Mockups (static HTML, no logic):
- `static/den/mockups/signup.html`: every sign-up state side by side.
- `static/den/mockups/admin.html`: the admin view with sample data, plus its other states.

Open them through the Den at `http://127.0.0.1:8787/static/den/mockups/signup.html` (and `admin.html`).

Wording rule for both screens: short sentences, everyday words, no "token", "server", "API",
"HTTP" or error codes on screen. We say **licence** (as the Den already does), **The Den**, and
**email**.

---

## Part A: First-open sign-up screen

### A1. Where and when

- A new page, `static/den/DenSignup.dc.html`. It fills the whole window, in place of the dashboard.
  No sidebar, no top bar, no tour.
- It shows only on a fresh install, until sign-up and activation are both done
  (rules in `SHAREABLE_PLAN.md` §5). If the app is closed halfway, it opens on the state it was in.
- The owner's own Den never sees it.

### A2. Layout (desktop and phone are the same column)

```
┌──────────────────────── window, bg #0A0E13 + coral glow at top ────────────────────────┐
│                                                                                        │
│                               ┌──────── card 440px ────────┐                           │
│                               │        (octopus 72px)      │                           │
│                               │   WELCOME TO THE DEN       │  ← eyebrow                │
│                               │   Let's get you set up     │  ← 30px title             │
│                               │   Tell us who you are...   │  ← 15px body              │
│                               │                            │                           │
│                               │   Your name                │                           │
│                               │   [ e.g. Priya Shah     ]  │  ← 46px input             │
│                               │   Work email               │                           │
│                               │   [ name@company.com    ]  │                           │
│                               │                            │                           │
│                               │   [   Get my licence    ]  │  ← 46px coral, full width │
│                               │                            │                           │
│                               │   🔒 privacy line          │  ← 12px, text-4           │
│                               └────────────────────────────┘                           │
│                                    The Den · version 2.4                               │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

| Part | Spec |
|---|---|
| Page | `bg-plain` `#0A0E13` with `radial-gradient(800px 500px at 50% 0%, rgba(255,123,92,0.10), transparent 60%)`. Content centred both ways, padding 40px 20px. |
| Card | max-width 440px, width 100%. `card` fill, border `rgba(255,255,255,0.07)`, radius 24, padding 32 (24 on screens under 480px). Shadow `0 24px 60px rgba(0,0,0,0.45)`. Enters with `denRise`. |
| Inside the card | One column, text centred for the top block, fields left-aligned. Gaps: mascot → eyebrow 14 · eyebrow → title 6 · title → body 8 · body → first field 24 · label → input 6 · field → field 14 · last field → button 20 · button → privacy line 14. |
| Octopus | The `crash.html` SVG at 72px, gentle `octo-wig`. In the success state it does `octo-dance` once. |
| Inputs | 46px tall, radius 12, padding 0 14px, 15px text. Name: `autocomplete="name"`, focused on open. Email: `type="email"`, `autocomplete="email"`, `inputmode="email"`, no auto-capitals. Enter in either field = press the button. |
| Button | Full width, 46px, radius 12, coral, 15px/700. Always pressable (we check on press, not by greying it out, so people are never stuck wondering why it won't work). |
| Footer | Under the card, 11.5px `text-4`: `The Den · version 2.4.0`. Nothing clickable. |

**Exactly two fields and one button** on the main screen. The "paste a licence key" path only
appears in the states that need it (A4.7, A4.8). It is never on the first screen.

### A3. Words (main screen)

| Slot | Text |
|---|---|
| Eyebrow | `WELCOME TO THE DEN` |
| Title | `Let's get you set up` |
| Body | `Tell us your name and email. We'll email you a free licence, and The Den switches on by itself.` |
| Label 1 / placeholder | `Your name` / `e.g. Priya Shah` |
| Label 2 / placeholder | `Work email` / `name@company.com` |
| Button | `Get my licence` |
| Privacy line (lock icon) | `We only use your email for your licence and account emails. Your work, files and chats never leave this computer.` |

### A4. States

Every state keeps the same card width and the same top block (octopus, title, intro), so it feels like one screen. Messages slot in above the button; the card only grows a little to fit them. Fields keep what the person
typed in every state, including errors and no internet.

| # | State | When | What changes |
|---|---|---|---|
| 1 | **Ready** | First open | Main screen as above. |
| 2 | **Fix a field** | Button pressed with a bad field | Red border on that field, message under it. Focus moves to the first bad field. The button stays as it is. |
| 3 | **Sending** | After a good press, waiting for the reply | Button: spinner + `Setting things up…`, not pressable. Fields dimmed (opacity .6) and locked. Under the button, `text-3` 12.5px: `This usually takes a few seconds.` After 15 seconds it changes to `Still working. Thanks for waiting.` |
| 4 | **No internet** | No connection when pressed, or the request can't get out | Amber banner above the button (see words). Button text becomes `Try again`. When the connection comes back, the banner turns teal: `You're back online. Press Try again.` We never send by ourselves. |
| 5 | **Something went wrong** | Any reply we don't expect, or 30-second time-out | Red banner above the button. Button `Try again`. |
| 6 | **Too many tries** | Rate limit reply | Amber banner. Button `Try again` stays pressable (the next press just shows the banner again if still too soon). |
| 7 | **Check your email** | Email was already signed up (`status: "exists"`), or the reply was lost after sending | Fields and button are replaced (see A5). Big mail icon, the email address in bold, and a small link `Got the email? Paste your licence key` that switches to state 8. Also `Wrong email? Go back` (returns to state 1 with fields filled). |
| 8 | **Paste your key** | From state 7, or if activation failed | One field (`Licence key`, mono, 3-line text box) and one button `Switch on The Den`. Errors under the field (see words). Link `Back`. |
| 9 | **You're in** | Sign-up worked and the licence switched on | Teal tick over the octopus, title `You're all set, Priya!`, a note that a copy was emailed, button `Open The Den`. This is the only state where the button leaves the screen. |

States 2–6 are "same screen plus a message". States 7–9 swap the card's content.

### A5. Words for each state

**2. Fix a field** (red, 12.5px, 6px under the input, with a small ⚠ icon)
- Name empty: `Please type your name.`
- Name too long (over 80): `That's a bit long. Please keep it under 80 letters.`
- Email empty: `Please type your email.`
- Email not valid: `That email doesn't look right. Check it for typos, like name@company.com.`
- Email domain not allowed (if the owner turns that rule on): `Please use your work email.`

**3. Sending**: button `Setting things up…`; helper `This usually takes a few seconds.`

**4. No internet** (amber banner, Wi-Fi-off icon)
> **You're offline.** The Den needs the internet once to set up your licence. Check your Wi-Fi, then press Try again.

Back online (teal banner): `You're back online. Press Try again.`

**5. Something went wrong** (red banner, ⚠ icon)
> **That didn't work.** It's not you, it's us. Nothing was lost. Please try again in a minute.

Small link under the banner, `text-3`: `Copy details for support` (copies a short error code, never shown on screen).

**6. Too many tries** (amber banner, clock icon)
> **Too many tries in a row.** Please wait a few minutes, then try again.

**7. Check your email**
| Slot | Text |
|---|---|
| Icon | 56px envelope in a 72px coral-soft circle |
| Title | `Check your email` |
| Body | `We've sent your licence to` **priya@company.com**`. It should arrive in a few minutes.` |
| Tip (text-3, 13px) | `Look for an email from The Den called "Your Den licence". If you can't see it, check your spam or junk folder.` |
| Main link (coral, 14px/650) | `Got the email? Paste your licence key` |
| Small link (text-3) | `Wrong email? Go back` |

Title for the "already signed up" case: `You've signed up before`, body
`So we've emailed your licence to` **priya@company.com** `again.` Everything else the same.

**8. Paste your key**
| Slot | Text |
|---|---|
| Title | `Paste your licence key` |
| Body | `Open the email from The Den, copy the long key, and paste it here.` |
| Field label | `Licence key` |
| Button | `Switch on The Den` (loading: `Switching on…`) |
| Link | `Back` |

Errors under the field:
- Empty: `Please paste the key from your email.`
- Not a real key: `That key didn't work. Make sure you copied all of it, from the first letter to the last.`
- Used on another computer: `This licence is already in use on another computer. Ask the person who shared The Den with you to move it to this one.`
- Switched off: `This licence has been switched off. Ask the person who shared The Den with you.`
- Offline: same amber banner as state 4.

**9. You're in**
| Slot | Text |
|---|---|
| Title | `You're all set, Priya!` (first name only) |
| Body | `The Den is ready. We've also emailed a copy of your licence to` **priya@company.com**`. Keep that email: you'll need it if you ever reinstall.` |
| Button | `Open The Den` |

### A6. Banner placement and sizes

- Banners sit between the last field and the button, 14px above the button.
- Radius 14, padding 12×14, 16px icon, 13px text, bold first sentence. Colours from `design.md`
  (amber, red, teal). `role="alert"` for red, `aria-live="polite"` for the rest.

### A7. Small screens and accessibility

- Under 480px wide: card padding 24, title 26px, the octopus 60px. The column is the same.
- The page must work with the keyboard only: Tab goes name → email → button. Enter sends.
- Error text is linked to its field (`aria-describedby`), and the field gets `aria-invalid="true"`.
- No time limit. Nothing auto-closes.

---

## Part B: Admin usage view (owner only)

### B1. Where

A plain page on the central server at `GET /admin` (`SHAREABLE_PLAN.md` §2.4). It is a standalone
page in the dashboard's style, dark only, made for a laptop screen but usable on a phone.

### B2. Layout

```
┌──────────────────────────────── max 1180px, padding 32 24 ────────────────────────────────┐
│ (octopus 28) DEN CENTRAL                                          [ Refresh ]  [ Lock ]   │  ← top bar
│ People using The Den                                                                      │  ← 26px title
│ Usage counts only. No work, files or chats are ever collected.                            │
│                                                                                           │
│ ┌ SIGNED UP ┐ ┌ ACTIVE THIS WEEK ┐ ┌ WAITING TO SWITCH ON ┐ ┌ MOST USED ┐                 │  ← 4 tiles
│ │ 14        │ │ 9                │ │ 2                    │ │ Projects  │                 │
│ └───────────┘ └──────────────────┘ └──────────────────────┘ └───────────┘                 │
│                                                                                           │
│ [🔍 Search by name or email        ]  [All 14|Active 11|Waiting 2|Off 1]   Sort [Last used▾]│ ← toolbar
│ ┌───────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ NAME ▾        EMAIL              JOINED       LAST USED ▼    TOP FEATURES      STATUS  │ │
│ │ (PS) Priya…   priya@…            2 Nov 2026   2 hours ago    Projects 42 CRM 7 …  ●Act │ │
│ │ …                                                                                      │ │
│ └───────────────────────────────────────────────────────────────────────────────────────┘ │
│ Showing 14 of 14 people · Updated 2 minutes ago                                           │
└───────────────────────────────────────────────────────────────────────────────────────────┘
```

| Part | Spec |
|---|---|
| Page | `bg` `#05080C` with the three dashboard glows. Content max 1180px, centred, padding 32px 24px 48px. |
| Top bar | Octopus 28px + eyebrow `DEN CENTRAL`. Right side: ghost buttons `Refresh` and `Lock` (34px). `Lock` forgets the admin key on this browser. |
| Title block | Title 26px/800 `People using The Den`. Line under it 13.5px `text-3`: `Usage counts only. No work, files or chats are ever collected.` 20px below to tiles. |
| Tiles | Grid `repeat(auto-fit, minmax(200px, 1fr))`, gap 10. Stat-tile style. **Signed up** (all users, caption `+3 this week`) · **Active this week** (used in the last 7 days, teal) · **Waiting to switch on** (`not_activated`, amber, caption `Signed up but not opened yet`) · **Most used** (feature name, caption `412 uses across everyone`). |
| Toolbar | 20px below tiles, flex, gap 10, wraps. Search input 38px, `flex: 1 1 280px`, magnifier icon, clear "×" when it has text. Status filter as a segmented control with counts. Sort as a 38px ghost select. |
| Table | Inside a `card` panel (radius 20, padding 6 0). Header row 38px; body rows 56px. |
| Footer line | 12px `text-4`, 12px below the table: `Showing 14 of 14 people · Updated 2 minutes ago`. |

### B3. Table columns

| Column | Width | Content | Sort by |
|---|---|---|---|
| Name | 20% | 30px avatar with initials + name (13.5px/650). Long names cut with "…", full name on hover. | A → Z |
| Email | 19% | 13px `text-3`. Cut with "…". | A → Z |
| Joined | 11% | `2 Nov 2026` (13px). Hover shows date and time. | Newest first |
| Last used | 12% | Friendly time (see below). Dot before it: teal if in the last 7 days, otherwise none. | Newest first (default) |
| Top features | 24% | Up to 3 feature chips (`Projects 42`), biggest first. If the user has more, a `+4` chip. If none: `No use yet` in `text-4`. | "Most active" = total uses |
| Status | 14% | Status pill. | — |

- Header cells: JetBrains Mono 10px, `.12em`, upper case, `text-4`. A sortable header shows a
  small arrow when it is the active sort and turns `text`. Click again to flip the order.
- Rows: line between rows `rgba(255,255,255,0.05)`; hover `rgba(255,255,255,0.03)`; cursor pointer.
  Clicking a row opens the **person drawer** (B5).
- Cell padding 0 16px. Numbers in chips use JetBrains Mono.

**Friendly times for "Last used":** `Just now` (under 2 min) · `14 min ago` · `2 hours ago` ·
`Yesterday` · `5 days ago` · after 30 days the date `3 Oct 2026` · never: `Not yet` in `text-4`.

**Status pills** (from `licence_status`):
| Value | Label | Colour |
|---|---|---|
| `active` | `Active` | teal |
| `not_activated` | `Waiting` | amber |
| `other_computer` | `Other computer` | blue |
| `revoked` | `Switched off` | red |

### B4. Search, filter and sort

- **Search** matches name or email, any part, ignoring capitals. It filters as you type.
  Placeholder: `Search by name or email`.
- **Filter** (segmented): `All` · `Active` · `Waiting` · `Switched off`, each with its count in
  JetBrains Mono `text-4`. (`Other computer` shows under `All` only.)
- **Sort** menu, label `Sort`: `Last used` (default, newest first) · `Joined` (newest first) ·
  `Name` (A–Z) · `Most active` (total uses). Same as clicking the headers; they stay in step.
- Search, filter and sort are kept in the page address (`?q=&status=&sort=`), so a refresh keeps them.

### B5. Person drawer

Opens from the right, 420px wide (full width on phones), `glass` panel, `denSlideR`, scrim behind.
Close with ×, Esc, or a click on the scrim.

| Part | Content |
|---|---|
| Head | 44px avatar, name (18px/750), email (`text-3`), status pill. |
| Facts | Two-column list, 13px: `Joined 2 Nov 2026, 10:31` · `Last used 2 hours ago` · `Total uses 61`. |
| All features | Eyebrow `ALL FEATURES`. One row per feature: name, bar (7px, coral, width = share of this person's top feature), uses (mono), last used (friendly time). Sorted by uses. |
| Privacy note | 12px `text-4`: `Only counts are collected: which part of The Den was used, how many times, and when.` |
| Actions | At the bottom, side by side: ghost `Move to a new computer` and danger `Switch off licence` (for revoked: ghost `Switch licence back on`). Both ask to confirm in a small inline box: `Switch off Priya's licence? Their Den will stop working within 6 hours. Their work stays on their computer.` Buttons `Switch off` (danger) / `Cancel`. |

### B6. Other states

| State | What shows |
|---|---|
| **Locked** (first visit, or after `Lock`) | Centred 400px card like the sign-up card. Eyebrow `DEN CENTRAL`, title `Owner sign-in`, one password field `Admin key`, button `Open`. Wrong key: `That key isn't right.` Too many tries: amber `Too many tries. Wait a few minutes.` |
| **Loading** | Tiles show skeleton numbers; table shows 6 skeleton rows. No spinner in the middle. |
| **No one yet** | Inside the table panel: octopus 72px, `No one has signed up yet`, `When a colleague installs The Den and signs up, they'll show up here.` |
| **No match** | `No one matches "pri"` and a link button `Clear search`. Tiles stay as they are. |
| **Can't reach** | Red banner above the table: `Couldn't load the latest numbers. Showing what we had at 10:42.` + `Try again`. If there is nothing to show, the banner sits alone in the panel. |

### B7. Phones (under 760px wide)

- Tiles go 2 per row. Toolbar stacks: search full width, then filter (scrolls sideways), then sort.
- The table turns into cards, one per person: avatar + name + status pill on line 1; email on
  line 2; `Joined 2 Nov · Used 2 hours ago` on line 3 (12px `text-3`); feature chips on line 4.
  Card padding 14, gap 8, radius 16.

### B8. What the admin view never shows

No chat text, file names, project names, client names, notes, folder paths, time spent, IP
addresses or computer names. Only: name, email, join date, licence status, and per-feature counts
with last-used times. This matches the data rules in `SHAREABLE_PLAN.md`.

---

## Part C: Hand-off notes for the builders

- Build the sign-up screen as a `.dc.html` page using the dashboard's inline-style pattern. The
  mockup uses classes only so it's easy to read; copy the values, not the class names.
- The feature labels (`Projects`, `CRM`, `Notes`…) come from the server's `label` field. The design
  assumes labels of 3–14 letters.
- Names in examples (Priya Shah and others) are made up.
- Not covered here: the wording and look of the licence email itself. The tip in state 7 assumes
  its subject line is **"Your Den licence"** and that it comes from **"The Den"**. Whoever writes
  the email should keep those two the same, or update this file.
