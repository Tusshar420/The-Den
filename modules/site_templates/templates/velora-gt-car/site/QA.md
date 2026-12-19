# QA — VELORA GT (upgrade 02)
Run date: 2026-12-11. Tooling: Playwright + headless Chromium with **software WebGL** (swiftshader). Production build served with `vite preview`; dev server used for chapter sweeps.

## Automated checks (script `velora_qa2`, plus a timing probe)
| Check | Result |
|---|---|
| Door closed before the Enter chapter | PASS |
| Manual door open, scroll on, reverse out: one shared door state (opens, holds, closes cleanly) | PASS (re-run with proper waits, see note 1) |
| Partial door holds when scrolling stops halfway (0.46) | PASS |
| Wheels turn with the car rolling in (26 rad over the 14 m roll-in) | PASS (see note 2) |
| Build written to the link; Undo; Reset; Undo after Reset | PASS |
| Summary download names paint, wheels, seat, trim, ambient and the same total as the panel | PASS |
| Shared link opened in a **fresh browser context**: same build, same paint colour on the car, same price | PASS |
| Malformed links (`#b=zzz`, too many parts, script text, too few parts) fall back to the default build | PASS (4 of 4) |
| No horizontal overflow: phone portrait 390, landscape 844x390, narrow 360 | PASS |
| No-WebGL fallback shows stills of the same car, 500 px+ wide | PASS |
| Reduced motion renders and is usable | PASS |
| No console or page errors across the run | PASS |

Notes
1. First run reported 4 failures in door and wheel checks. Cause: the test read values before the slow software renderer had drawn frames, and `?capture=1` pins the car in place. With polling waits and a real scroll the same checks pass. No code change was needed.
2. The test of wheels must run without `?capture=1`.

## Visual review (frames actually viewed)
Frames viewed by the author on 2026-12-11: front three-quarter reveal, wheel close-up, door open, seated cockpit, seats, configure (default, Deep Verdant + Saddle Tan), phone portrait chapters 2, 3, 4 and 6, no-WebGL stills. Evidence images are in `showcase/shots/`. This is the author's own review, not an independent one; no score is assigned.

## Not verified
- Real-GPU frame rate and real phones. Safari and Firefox.
- Screen reader pass.
- A hold-to-compare screenshot parity check and the "Change wheels" click were verified by script earlier or only by code path; see the run log if re-testing.

## Evidence kept private
`_private-evidence/before/` holds the original (box-built car) showcase for before/after comparison. It is not part of the client-facing `showcase/`.

# QA — M5 page (`m5.html`), 2026-12-11
Tooling: Playwright + headless Chromium, **software WebGL**, dev server, `?q=low`. Software rendering is slow, so speeds and distances in these runs are lower than on a real GPU.

| Check | Result |
|---|---|
| Physics unit tests (17): no creep, brake wins, same distance at 30/60/144 fps, gear rules, Ackermann, rear steer ≤ 1.5°, assist, auto-stop | PASS |
| Wheel spin direction, all four wheels, measured on world positions | PASS |
| Front wheels steer with Ackermann (inner > outer), left turn = left | PASS (33° / 24° measured) |
| Start → seated → READY at P / 0 km/h → D → accelerate → left bend → brake → exit | PASS (frames in `showcase/m5/`) |
| Cancel in the middle of the start sequence returns to the tour, engine off | PASS |
| Reverse (R) then stop | PASS |
| Window blur pauses and clears all inputs | PASS |
| Exit drive returns to the tour, engine off | PASS |
| Build link, Undo, shared link restores paint | PASS |
| No horizontal overflow at 360, 390, 768, 1440, 1920 and 844x390 landscape | PASS |
| No page errors in any run | PASS |

## Not done or not verified
- **Not the BMW M5:** see `ASSET-GAPS.md`. Right-hand drive, door hinge on a real G90, 951 M wheel: unverified.
- Screen recording: **not produced** (the headless recorder gave an empty file). Stills only.
- The underpass and second right bend were not reached in a run (slow software GL). Route is unit-tested only.
- Sound: code-path run only. No one has listened to it. Real-GPU frame rate, real phones, Safari, Firefox, screen reader: not tested.
- Touch steering and pedals: wired and clamped, not tested on a touch device.
- Hold-to-compare, Studio/Daylight, Save and Download: built, not exercised in this run.
- Before/after: the "before" is the unchanged `index.html` and its existing `showcase/shots/`.
