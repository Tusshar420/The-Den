# QA results (Playwright, Chromium headless)
Run date: 2026-12-11. `npm test` passes (6 logic tests). Browser script: 44 checks, 0 failed.

- PASS — lazy loading: only the visible filmstrip frames are drawn on first paint (5 of 40)
- PASS — opens stopped on film 1; never autoplays; no audio or video elements
- PASS — play advances time; Space pauses and the time holds; timecode shows frames
- PASS — scrub bar jumps to the right film (frame 240 = 10.0 s = film 2)
- PASS — dragging the filmstrip 192 px left moves forward 3.0 s; dragging right goes back (reverse)
- PASS — click on the strip seeks; ← = 1 frame, Shift+← = 1 s; Home and End work
- PASS — genre filter leaves the right films in order; Index lists 8 rows; A–Z sort
- PASS — reel keeps the order added; reorder with the arrow buttons; survives refresh
- PASS — Play reel uses the reel in the chosen order and rolls from each film into the next (hum → lowtide → meridian); end card at the end; Play again restarts
- PASS — run sheet downloads with running timecodes
- PASS — case study opens from the URL and from the desk; Esc closes and returns; Play from the case study works
- PASS — screening mode fills the window and plays; controls hide when idle; Esc leaves and pauses
- PASS — no-canvas fallback shows poster cards and playback time still advances
- PASS — a failure while drawing shows the poster card instead of a broken screen
- PASS — reduced motion plays calmly; first Tab lands on the skip link
- PASS — no horizontal overflow at 320, 390, 768, 1440, 1920 px
- PASS — no console or page errors

Fixes during QA: end card and empty-reel message were covering the screen (a hidden-attribute override); header overflowed at 320 px; Index table overflowed by 6 px at 320 px; a test used the wrong button after Play reel (test fixed, app unchanged).
**Unverified:** real touch devices, true browser full-screen (headless refuses it, so only the full-window fallback was exercised), Safari/Firefox, screen reader, real-device frame rate, Lighthouse.

## Upgrade 02 (2026-12-11)
- Not changed in this round. The footage rebuild was **not started**; see README "Status after upgrade 02" for the sourcing path and what blocks it.
- Existing checks from round 1 (44 browser checks, 6 logic tests) stand for the unchanged site.

## Upgrade 02: real footage (2026-12-11)
Tooling: Playwright + headless Chromium (VP9 playback works). Production build on `vite preview`.
New run `ns_qa2`: **23 checks, 0 failed**. Logic tests: 6 of 6 pass (the content test now requires a credited source and in/out for every film; the run-sheet test checks credits).
- All eight excerpts: monitor shows real footage (not black), and the picture at the start differs from the picture near the end. PASS x8.
- Play advances the clock and the picture changes while playing. PASS.
- All 40 filmstrip frames come from the footage and load. PASS.
- Case study shows source, creator, licence and in/out; the CC BY clip shows attribution and a licence link. PASS.
- Reel of two excerpts keeps its order; the run sheet lists timecode, source in/out and licence, and no longer says "drawn in code". PASS.
- Blocked file: poster (a real frame) with Retry and Skip, never a drawing; Skip moves on; Retry works once the file is reachable. PASS.
- No-canvas mode shows the poster still; no horizontal overflow at 390 px; genre filter narrows to one excerpt; no console or page errors. PASS.
Not verified: the round-1 44-check script was not re-run (it relies on drawn canvas thumbnails and was replaced by the checks above); real-GPU frame rate; Safari/Firefox playback; touch devices; real full-screen.
Frames viewed by the author: desk with Tears of Steel excerpt, case-study dialog with credit, phone view. Independent visual review: **pending**. Before/after evidence is in `_private-evidence/`.
