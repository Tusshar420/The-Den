# QA results (Playwright + Chromium headless with real Web Audio, software WebGL)
Run date: 2026-12-11.

- PASS — no audio context before user gesture
- PASS — playing: every layer produces signal ({"bass":0.421,"rhythm":0.455,"melody":0.002,"voice":0})
- PASS — all four layers audible in the mix ({"bass":1,"rhythm":1,"melody":0.6,"voice":0.189})
- PASS — isolating Bass silences the other layers ({"bass":1,"rhythm":0,"melody":0,"voice":0})
- PASS — pulling the Rhythm fader to 0 silences rhythm and leaves the rest ({"bass":1,"rhythm":0,"melody":0.629,"voice":0.1073})
- PASS — Mute silences Melody only
- PASS — sculpture responds to each layer while playing ({"bass":0.736,"rhythm":0.777,"melody":0.444,"voice":0.143})
- PASS — pausing: levels fall to zero and the sculpture stops moving ({"bass":0,"rhythm":0,"melody":0,"voice":0} {"bass":0,"rhythm":0,"melody":0,"voice":0})
- PASS — pausing suspends the audio context (suspended)
- PASS — resume plays again
- PASS — preset change updates the live label and mix (Low Tide · 84 BPM · playing)
- PASS — preset sets its own fader positions (0.75)
- PASS — Reset restores preset values (0.9/false)
- PASS — Replay restores the saved mix and plays from the start ({"b":0.2,"s":true,"p":true,"bar":0})
- PASS — saved mix survives refresh
- PASS — no page errors
- PASS — no horizontal overflow at 390px
- PASS — no horizontal overflow at 320px
- PASS — no horizontal overflow at 768px
- PASS — no horizontal overflow at 1920px
- PASS — 2D fallback visualiser works without WebGL and audio still plays

Fixes made during QA: the Voice layer was almost inaudible (peak level 0.025) and was raised ~4x; faders showed one accent colour instead of per-layer colours; the mixer forced horizontal overflow on 390/320 px phones (grid min-width) and was fixed.
**Unverified:** how it sounds on real speakers/headphones, iOS Safari autoplay unlock, battery/CPU on phones, keyboard-only mix save/replay by a human.

## Upgrade 02 (2026-12-11)
- Not changed in this round. The stems rebuild was **not started**. Listening quality cannot be judged here.
