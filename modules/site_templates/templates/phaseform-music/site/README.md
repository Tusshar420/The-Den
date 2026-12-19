# PHASEFORM — a sound instrument you can play (concept)

A browser instrument with four synthesised layers (Bass, Rhythm, Melody, Voice) and a 3D sculpture driven by the **real audio signal**. All sound is generated live with the Web Audio API: no samples, no downloads. Concept project by **Kodeaura7**.

## Run
```bash
npm ci
npm run dev       # dev server
npm run build     # production build in dist/
npm run preview   # serve the build
```
Sound starts only after you press **Start sound** (never on page load).

## What works
- Lookahead step sequencer, 3 presets (Night Drive 108 BPM, Low Tide 84 BPM, Glass Room 126 BPM), each with its own patterns, tempo, swing, filter, space and fader positions.
- Per-layer **fader**, **mute (M)** and **isolate (S = solo)**, plus master **Filter** and **Space** (tempo-synced delay).
- **Reset** returns to the preset. **Save mix** stores your fader/mute/solo/FX/preset in the browser; **Replay** reloads that mix and plays it from bar one.
- Sculpture: the core swells and roughens with **Bass**, the amber shard ring kicks and spins with **Rhythm**, an orbiting cloud answers **Melody**, and surface ripple and colour answer **Voice**. Each reads its own layer's analyser, so isolating or muting a layer changes only its motion.
- **Pause** suspends the audio context; levels fall to zero and the sculpture stops completely (tested). Motion is a function of audio energy only; there is no idle animation.
- Space bar toggles play when no control is focused. Reduced motion scales visual movement down to 35%. No WebGL → a 2D bar visualiser; audio still works.

## Customise
Patterns, tempos, layer names/colours: `src/presets.js`. Sound design: `src/audio.js`. Visuals: `src/viz.js`.

## Status after upgrade 02: NOT UPGRADED (still synthesised layers)
The brief asks for licensed stems, per-layer mute and solo, and a sculptural object driven by the audio signal. **None was built.** Layers are still generated in the browser. The visual core already reacts to the live audio analysers.

What is missing, exactly:
- **Licensed stems** (drums, bass, pad, lead or voice) in one key and tempo, 30-60 seconds, loopable, as compressed audio under 3 MB each. Candidates to check: Creative Commons multitrack stems (CC0 or CC BY) from Free Music Archive, Freesound, or Wikimedia Commons audio. None downloaded or licence-checked yet. Audio cannot be judged in this environment, so a human listening check is required.
- Mute/solo controls per layer, and a rebuilt object (instanced geometry driven by band energy). The existing analyser wiring in `src/` can be reused.

Where it goes: `public/stems/*.ogg|mp3`, logged in CREDITS.md. How to verify: listen on speakers (layers stay in time, solo isolates one stem), and view frames that show the object changing with the signal.

## Known gaps (honest)
- Sounds are simple subtractive synthesis; they are musical but not studio-grade, and the Voice layer is a formant-filtered saw pad, not a sung voice.
- No recording/export of audio; "save and replay" stores the mix settings, not a rendered file.
- Tested in headless Chromium (real Web Audio graph and analysers, software WebGL). **Unverified:** listening quality on real speakers, iOS Safari audio unlock behaviour, latency on real devices.
