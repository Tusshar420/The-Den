# VELORA GT — interactive launch experience (concept)

A fictional performance car. Scroll drives one continuous camera journey: reveal → exterior → through the driver's door → cockpit → seats → configurator. Concept project by **Kodeaura7**. VELORA GT, its specs and prices are fictional.

## Run
```bash
npm ci            # clean install from the lockfile
npm run dev       # dev server
npm run build     # production build into dist/
npm run preview   # serve the production build at http://localhost:4173
```
Node 20+ recommended (built with Node 26). Deploys as static files: upload `dist/` anywhere (`base` is `./`).

## What works (tested, see QA.md)
- **A real 3D car**: a licensed, high-detail concept car model (CC-BY 4.0, see CREDITS.md) in a studio with a mirror floor, weighted tyres and soft contact shadows. Nothing in the car is built from boxes or tubes.
- Scroll-driven camera journey in six chapters, forward and reverse: **Reveal** (lights wake, wheels turn with the distance travelled) → **Exterior** (low arc; the wheel marker is a "Change wheels" shortcut into the configurator) → **Enter** → **Cockpit** → **Seats** → **Configure**. Chapter buttons, keys `1`-`6`, **Skip tour**, free **Orbit** (`O`, `Esc` to return).
- **Enter**: scroll or use the door handle; both drive one shared door state, so the door never opens twice or snaps. The camera passes through the doorway to a seated eye point.
- **Cockpit**: the instrument cluster wakes; **Comfort / Sport** changes cluster, display and lighting.
- **Seats**: upholstery and ambient colour change live in the cabin.
- **Configure**: paint, wheels, trim, upholstery and ambient light show on the car immediately (the camera moves to the part you are editing), then **See whole car**; **hold to view default**; **Undo**, **Reset**; **Studio / Daylight**; save (this device), copy share link, downloadable build summary.
- Share links restore the build in a fresh browser; malformed links fall back safely to the default build.
- Phones: portrait gets its own camera framing and a bottom-sheet panel; landscape tested.
- Accessibility: keyboard chapters, visible focus, skip link, reduced motion, no autoplay audio.
- No-WebGL fallback: still frames of the same car per chapter; the configurator still works.

## Customise
- Content, colours, prices: `src/config.js`. Camera journey: `src/path.js`. Model loading and materials: `src/car.js`. Studio: `src/studio.js`. Screens: `src/screens.js`.

## Known gaps (honest)
- The model has a **centre driving position**; it is not a four-seat GT. The brief's "back seats" are not present.
- Only **one wheel design** exists in the model, so the wheel options are finishes (gunmetal, machined, gloss black), not different shapes.
- Cabin ambient light is a procedural glow, not a modelled light strip.
- The model is a concept body that resembles a production style car; it is presented as the fictional VELORA GT.
- Frame rate was measured only in software-rendered Chromium. Real-GPU and real-phone pacing is **unverified**. Safari and Firefox are untested.
- The car file is 11 MB (not yet compressed with Draco/meshopt); first load on slow mobile data will be noticeable.

---

## M5 page (`m5.html`) — added 2026-12-11

A **new page** next to the original. `index.html` is unchanged. Checkpoint of the old state: `../../_checkpoints/pre-m5-velora-gt.tgz`.

- Run: `npm run dev`, then open `/m5.html`. Build: `npm run build` (both pages are built).
- Try first: press **Start muted** (or Start with sound). You enter, the door closes, the engine starts, you reach READY at P / 0 km/h. Pick **D**, hold **W**, steer with **A/D**.
- Controls: W/S or arrows = accelerator and brake, A/D = steer, C = camera, M = mute, Esc = pause. Touch has a wheel and two pedals.
- Code: `src/m5/` (route, sim, audio, world, record, main). Unit tests: `node --test tests/m5-sim.test.mjs`.
- **Development rig:** the car is a stand-in, not the BMW M5. See `ASSET-GAPS.md` for what is missing and how to add it.
- Disclaimer on the page: Independent interactive concept by Kodeaura7. Not affiliated with or endorsed by BMW AG.
