# COURT & VOID — architecture studio site (concept)

A fictional studio. No framework: vanilla JS + SVG + Vite. Concept project by **Kodeaura7**; every project and client is invented.

## Run
```bash
npm ci
npm run dev       # dev server
npm run build     # production build in dist/
npm run preview   # serve the build
npm test          # content checks (node:test): rooms fit the plan grid, don't overlap, valid materials
```

## What it does
- **Line → facade hero.** Scroll draws a construction grid, then the outline, then stone panels, glass, brise-soleil fins, shadow and people for scale. Reduced motion shows the finished facade at once.
- **Archive.** Filter by type and years, sort newest / A–Z (filters combine). Hover or focus a row to preview its elevation.
- **Plan as navigation.** Inside each project, the floor plan is the menu: click or press Enter on a room and its illustration and design notes appear; the room is kept in the URL, so the link and a refresh restore it.
- **Return to archive** restores the previous filter and scroll position (also with the browser Back button).
- **Shortlist → design brief.** Add projects, write what you're building, download a one-page HTML brief (stays on your device).

## Customise
All content is in `src/data.js` (projects, rooms, palettes, materials). The illustration engines are `src/facade.js` and `src/roomart.js`. Colours/type: CSS variables at the top of `src/style.css`.

## Status after upgrade 02: NOT UPGRADED (still concept illustrations)
The brief asks for real photographs or renders, a plan linked to the photo, and a drawing/photo comparison slider. **None was built.** The site is unchanged and labels its pictures "concept illustration".

What is missing, exactly:
- **Rights-cleared architectural photographs or renders** for each project (3 to 6 images per project, 2000 px wide). Likely sources to check, not yet checked file by file: Wikimedia Commons (CC BY / CC BY-SA / public domain interiors and exteriors), Unsplash and Pexels (free licence; terms must be read and recorded). The pictures must match the fictional projects' descriptions, which is why none were bulk-downloaded blindly.
- A comparison slider component (drawing over photo) and plan-to-photo hotspots (about a day of work once images exist).

Where it goes: images in `public/photos/<project>/`, entries in `src/data.js`, each logged in CREDITS.md with source URL, creator, licence, allowed uses, attribution and modifications. How to verify: open each project page at 390, 768 and 1440 px, drag the slider, click a plan room and check the matching photo opens.

## Known gaps (honest)
- No photography. Room "photographs" are **generated one-point-perspective illustrations** and labelled "concept illustration". They are distinct per room but are not realistic images.
- No contact form, no live URL.
- Mobile: the hero drawing is small on narrow phones (kept legible, not enlarged).
