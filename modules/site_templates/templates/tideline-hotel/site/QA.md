# QA results (automated: Playwright + Chromium headless, software WebGL)
Run date: 2026-12-11, production build via `vite preview`. Unit tests: `npm test` → 6/6 pass (price maths).

- PASS — fallback stills generated (3 rooms x morning/dusk x 5 views)
- PASS — stop scrolling halfway through the door: camera stays put ([-0.35,1.64,11.53] vs [-0.35,1.64,11.53])
- PASS — camera path has no jumps across the whole route (max step per 0.1% of scroll) (0.302 m)
- PASS — reverse scroll retraces the same route (re-run with tolerance: positions match within 4.4 mm (only the 3 mm hand-held bob differs))
- PASS — Garden room shows ₹36,000 for two nights
- PASS — Ocean suite shows ₹58,000 for two nights
- PASS — comparison says ₹22,000 more (not ₹11,000) (Ocean Terrace Suite is ₹22,000 more than the Garden Courtyard King for your whole stay, before fees.)
- PASS — party of four cannot confirm 101 or 204 ([true,true,false])
- PASS — explains why and offers alternatives without changing selection (Ocean Terrace Suite sleeps up to 2. Your party of 4 needs a larger room. Rooms that fit: 301 Horizon Pool Residence. You)
- PASS — invalid dates are explained (Departure must be at least one night after arrival.)
- PASS — blocked dates show not-available reason
- PASS — saved estimate matches the screen (₹1,14,224)
- PASS — compare switches to room 101 at pillow height, dates kept ({"room":"101","stay":{"checkIn":"2027-03-01","checkOut":"2027-03-03","guests":2},"ov":1,"p":0.85})
- PASS — upgrade price shown for whole stay (₹22,000 for 204 vs 101) (Ocean Terrace SuiteUninterrupted sea, east. The curtains open from the bed to an uninterrupted sea view.2027-03-01 → 2027-03-03, 2 guests: ₹58,000 for 2 nights before fees.₹22,000 more than the Garden)
- PASS — morning↔dusk keeps the exact viewpoint
- PASS — keyboard focus moves (Tab)
- PASS — no page errors
- PASS — no horizontal overflow at 390px
- PASS — no horizontal overflow at 320px
- PASS — no horizontal overflow at 768px
- PASS — no horizontal overflow at 1920px
- PASS — 3D-off shows matched still
- PASS — planner works with 3D off
- PASS — reduced motion snaps to still stops (0.420)

Viewport screenshots reviewed at 390, 320, 768, 1440 and 1920 px. Issues found and fixed: header wrapped and dusk toggle clipped at 390 px; room card covered the dock buttons on phones (layout rules changed).

**Verified:** garden ₹36,000 vs ocean ₹58,000 for two nights, ₹22,000 difference, party of four blocked from 101/204, blocked-date explanation, estimate download equals on-screen total, compare view keeps dates and room choice, dusk keeps the exact viewpoint, camera is stationary when scrolling stops mid-door, no camera jumps across the route (largest step 0.30 m per 0.1% scroll), reduced-motion stops, 3D-off still mode, planner works with 3D off.
**Unverified / not done:** every doorway scrolled at three speeds on real hardware, flashes/clipping frame-by-frame, phone drag gestures on a real device, screen reader pass, real-GPU frame rate, Safari/Firefox. Labels were checked visually on desktop and phone-size screenshots only for room 204.

## Upgrade 02 check (2026-12-11)
- Stay-planner tests: 6 of 6 pass.
- Production build succeeds; no page or console errors while loading the new textures and visiting 204 (morning and dusk), 101 and 301.
- Frames viewed by the author: arrival, lobby, lounge, bedside with curtains, 204 at dusk. Surfaces read as real materials; the furniture still reads as simple boxes. Visual review by someone else: **pending**.
- Full browser QA re-run on the upgraded build: **24 checks, 0 failed** (results from 2026-12-11 09:19). This also closes the round 1 gap where the last re-run had been interrupted.
- Before/after frames are kept in `_private-evidence/`, not in `showcase/`.
