# ASSET-GAPS — VELORA GT / 03 M5

The M5 page (`m5.html`) runs today on a **development rig**. The car on screen is the licensed
"Car Concept" model already used by the first page. It is **not** the BMW M5 Sedan (G90). The
page says so on screen. Nothing was swapped in quietly. The first page (`index.html`) is untouched.

## What is missing

| # | Missing item | Why it matters | Where it goes | Format and rig needs | Permission needed | Acceptance test |
|---|---|---|---|---|---|---|
| 1 | BMW M5 Sedan (G90) body model | The car on screen must be the G90 | `public/m5/g90.glb` (the page checks for this file and changes its label if it exists) | glTF/GLB, metres, +Z forward, separate meshes for body, glass, lights, wheels, tyres, discs, calipers | A licence that allows web use. CC-BY needs credit. CC-BY does **not** clear BMW logos or trademarks | Front 3/4 shows a G90 in Isle of Man Green |
| 2 | Right-hand-drive interior | India spec is RHD. The stand-in has a centre seat | Same GLB or `public/m5/g90-interior.glb` | Wheel on the right. Dash, cluster, console, pedals, seat as named nodes | Same as above | Seated view shows the wheel on the right and pedals lined up with it |
| 3 | Separate right-front door and hinge | The door must open on a real hinge line | In the GLB, pivot at the hinge | Door as its own node, pivot on the A-pillar hinge | Same | Door opens to about 70° and closes with no gap or clipping |
| 4 | Four wheel pivots, discs, calipers | Per-wheel spin and steer need clean pivots | In the GLB | Hub-centred pivots. Steer pivot separate from spin pivot | Same | One wheel turn per 2πr of travel. Front wheels steer with Ackermann |
| 5 | Verified 951 M wheel and a second verified design | Hero build uses 951 M Black, 20" front / 21" rear | In the GLB or `public/m5/wheels/` | Two wheel meshes checked against BMW press images | Same | Both match the real option. The "rig preview only" label can go |
| 6 | Steering wheel, pedal meshes, red Start/Stop button | Cabin animation | In the GLB | Wheel pivot on the column axis. Pedal arms with hinge | Same | Wheel turns with input. Pedals move. Button presses |
| 7 | Rights-cleared M5 / V8 sound | Sound is synthesised today | `public/m5/audio/` | Start, idle loop, rev loops by rpm, shift, door, latch, tunnel reverb. WAV or OGG | Licence for web use | A/B against the synth. Loops are seamless. No sound on load |
| 8 | Hero-build facts | The figures come from public BMW pages | `src/m5/record.js` | Source URL per figure | None; sources are listed | Every figure links to its source |

## Candidates found (not downloaded)

CC-BY G90 M5 models exist on Sketchfab. **Downloading needs a signed-in Sketchfab account.** I did not
create one or sign in. If you download one yourself, put it in a new empty folder and tell me the
path. Check its licence and the author credit first. I will then check items 2 to 6 on it.

## Built and tested without these assets

- Route, bicycle-model physics, Ackermann steering, rear steer up to 1.5°, auto gearbox: 17 unit tests pass.
- Cancellable start sequence, drive mode, four cameras, rear view, touch and keyboard controls.
- Configurator: five paints, three leathers, two wheel finishes, Studio/Daylight, hold to compare, Undo, Reset, Save, Copy link, Download.
- Simulated V8 sound, off until you press Start with sound, labelled simulated.
- Stand-in limits: centre seat (not RHD), one wheel design, concept body.

## Reference photos (9 supplied by the owner, used as reference only)
Used to check the look, not copied into the page. Findings: Isle of Man Green reads as a teal-green (measured about #115249 to #235e58 in the lit panels), so the paint swatch was changed from 0x0f4a38 to 0x0d5046. They also show a carbon roof and spoiler, split tail-lights, quad exhausts and a multi-spoke bi-colour wheel. The stand-in body has none of these shapes. They are BMW press images, so they are not used as textures.
