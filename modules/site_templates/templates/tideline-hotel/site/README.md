# TIDELINE — a luxury coastal hotel you can walk through (concept)

A fictional boutique hotel above the sea. Scroll to walk from the entrance canopy, through the lobby, pick up the key, down the corridor, through a moving door into one of three rooms, and out to the view. Concept project by **Kodeaura7**. Hotel, rooms, rates, fees and policies are fictional demonstration values.

## Run
```bash
npm ci
npm run dev        # dev server
npm run build      # production build into dist/
npm run preview    # serve production build
npm test           # stay-planner maths (node:test, no browser needed)
```
Static output; `base` is `./` so `dist/` can be hosted anywhere.

## What it does
- **One continuous walk:** arrival → lobby → key on the desk → corridor (the number on the key is the door you reach) → latch turns, door swings in, a line of sun crosses the floor → bedside → lounge/bath → pillow height facing the curtains → they part, glass doors slide → terrace.
- **Three genuinely different rooms**, each with its own geometry, route and reveal:
  - 101 Garden Courtyard King: timber screen slides aside onto a shaded courtyard with a reading chair under a fig tree.
  - 204 Ocean Terrace Suite: curtains open from the bed onto an uninterrupted sea view and terrace.
  - 301 Horizon Pool Residence: dining, king bedroom, living room, glass wall slides away to a private plunge pool whose edge meets the horizon.
- **Morning ↔ dusk** from exactly the same viewpoint: sun position, sky, sea and exposure change, and bedside/ceiling lamps switch on. It is a lighting change, not a colour filter.
- **Compare the view from bed:** same pillow height and framing in each room; shows the price difference for the *whole* selected stay.
- **Labels** pinned to real objects, a **floor plan** with "You are here" and view jump buttons, **Look** buttons and horizontal drag to look around (vertical scroll stays native on phones).
- **Stay planner** with one editable dataset (`src/data.js`): dates, guests, capacity checks, availability, itemised estimate with clearly labelled *demo* service charge and GST, extras, itinerary from the hand-drawn property map, saved rooms, downloadable summary. Everything is stored locally; **nothing is booked, no payment, no personal details collected.**
- Keyboard focus, skip link, reduced motion (snaps between still stops), and a **3D-off mode** with matched still frames (`public/stills`).

## Customise
Rooms, rates, availability windows, inclusions, extras, fees: `src/data.js`. Camera routes and label anchors: `src/path.js`. Geometry and lighting: `src/world.js`. Planner logic: `src/plan.js` (covered by `tests/plan.test.js`).

## Status after upgrade 02: LIMITED PREVIEW (rooms are not yet believable places)
What changed: floors, walls and the lobby now use real photographic PBR surfaces (oak planks, plaster, marble), mapped in world space. Everything else is unchanged and still works, including the stay planner (6 tests pass).

What is **not** done, exactly:
- **Furniture, beds, bedding, curtains, bathroom fittings and plants are still simple boxes and tubes.** No rights-cleared hotel-grade models were found: Poly Haven (CC0) has chairs, tables, vases and lamps but no modern bed, bedding, curtains or bathroom set.
- **Real HDRI sky and sea are not wired in.** Two CC0 skies are downloaded in `public/assets/hdri/`; the sky is still the procedural gradient. To finish: sample the two skies in the sky shader in `src/world.js`, mixed by the morning/dusk value, rotated so the sun matches `MORN.sunDir`/`DUSK.sunDir`.
- Room specs from the brief (door numbering, bed sizes, terrace, pool edge) are as before; the "believable places" rebuild was **not** performed.
- The 3D-off stills in `public/stills` were rendered before the new surfaces.

Where the missing assets go: models in `public/assets/models/`, placed from `src/world.js` (functions that build each room), each logged in CREDITS.md. How to verify: open `?capture=1`, run the room shots in `QA.md` (204 door, curtains, terrace, compare; 301 dusk; phone price comparison) and view the frames.

## Known gaps (honest)
- Real-GPU performance and real touch devices are **unverified**.
- Lighting is direct sun with shadow maps plus ambient fill; no baked global illumination.
- Bathrooms in 301 are implied by labels rather than modelled as separate enclosed rooms.
