# NIGHT SHIFT — a director's editing desk (concept)

A fictional small studio's editing desk, loaded with **real, openly licensed or public-domain film excerpts**. No framework: vanilla JS + Canvas 2D + Vite. Concept project by **Kodeaura7**. The studio is invented; the footage is real and credited under every film.

## Run
```bash
npm ci
npm run dev       # dev server
npm run build     # production build in dist/
npm run preview   # serve the build
npm test          # logic tests (node:test): timecode, sequences, reel order, filters, run sheet, content checks
```

## What it does
- **Editing desk.** A cinema-ratio screen, transport controls, a scrub bar and a running timecode (24 fps, `HH:MM:SS:FF`).
- **Draggable filmstrip.** The playhead stays still and the strip moves under it. Drag it, click a point on it, or focus it and use ← → (one frame) and Shift+← → (one second), Home and End. Filmstrip frames are real stills cut from each excerpt and load lazily.
- **Timeline ⇄ Index.** The Index is a sortable table of all films (order, A–Z, shortest, newest).
- **Genre filters** (Noir, Sci-fi, Horror, Drama, Documentary, Music) apply to both views and to what plays.
- **Case studies.** Brief, approach and what went into each film, in a native dialog (Esc closes it; the link is shareable).
- **Your reel.** Add films with “+ Reel”, reorder them, remove them, and press Play reel. The screen plays your chosen films in your order, one after another. A run sheet with running timecodes can be downloaded. The reel is saved on your device.
- **Screening mode.** Full-screen playback (or full-window if the browser refuses full-screen). Controls fade after a few seconds; Esc exits.
- **Fallbacks.** If drawing is unavailable (`?nocanvas` forces this for testing) or a film fails to draw, a poster card is shown and everything else still works.

## Accessibility and motion
No autoplay and no sound. Space plays and pauses. Every control is a button or input with a label and a visible focus ring. The scrub bar announces timecode and film title. Reduced motion plays at a calmer frame rate. No flashing: nothing changes brightness more than a few times a second.

## Customise
Films and their text: `src/data.js`. Footage files, posters and strip frames: `public/footage/` (`<id>.webm`, `<id>.jpg`, `<id>-s/NN.jpg`). Timecode, sequence and reel logic (pure, tested): `src/seq.js`. Colours/type: CSS variables at the top of `src/style.css`.

## Footage (upgrade 02)
Eight silent excerpts, one or two per genre. Each is trimmed from the source named in its case study, centre-cropped to 2.39:1, picture only, and re-encoded to VP9 (about 0.2 to 1.1 MB each, 5.6 MB in all). All files are served from this project; there is no runtime hotlink. Full credits and the source in/out points are in CREDITS.md and in each film's case study.

| # | Film on the desk | Genre | Source | Licence |
|---|---|---|---|---|
| 1 | Night Rooftop | Noir | Woman on the Run (1950), 2:30-2:40 | Public domain per Commons |
| 2 | The Rig | Sci-fi | Tears of Steel (2012), clip 0:07-0:16 | CC BY 3.0, Blender Foundation |
| 3 | Ten Minutes to Three | Horror | Night of the Living Dead (1968), clip 0:01-0:09 | Public domain per Commons |
| 4 | The Briefing | Drama | Tears of Steel (2012), clip 0:14-0:25 | CC BY 3.0, Blender Foundation |
| 5 | The African Chameleon | Documentary | Natuurwonderen / Ditmars (1915), 0:17-0:27 | Public domain per Commons |
| 6 | The Rhythm Boys | Music | King of Jazz (1930), 0:24-0:33 | Public domain per Commons |
| 7 | Two Men on a Stair | Noir | Woman on the Run (1950), 7:10-7:18 | Public domain per Commons |
| 8 | The Search | Drama | Woman on the Run (1950), 11:30-11:42 | Public domain per Commons |

How it works: the monitor draws the current frame of a hidden video onto the canvas; scrubbing seeks the video; the reel plays chosen excerpts in order and the run sheet lists each with timecode, source in/out and licence. If a file fails, the poster (a real frame) shows with **Retry** and **Skip this film**.

Honest notes on genres and sourcing:
- "Public domain" is **as stated on each Wikimedia Commons file page**. It was not independently cleared by a lawyer; check each page before commercial use.
- Genre labels are the desk's. Drama is covered by a character scene from Tears of Steel and a dialogue scene from the 1950 noir; the second is a noir film filed under Drama for its performance.
- No sound: the excerpts are silent, so the desk makes no audio promise.
- Sources are 1.2 GB and 300 MB files; only the first part of the 1950 film was downloaded to cut the three excerpts.

## Known gaps (honest)
- The monitor redraws a video frame every animation frame, so very low-end devices may drop frames. Real-device performance is unverified. VP9 WebM plays in current Chrome, Edge, Firefox and Safari 14+/macOS 14+, but only Chromium was tested.
- Full-screen depends on browser permission; the full-window fallback is used when refused.
- No live URL. Not tested on real touch devices, Safari, Firefox, or with a screen reader.
