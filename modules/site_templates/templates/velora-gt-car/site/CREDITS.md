# Credits & licences

## 3D asset (real, rights-cleared)
| Field | Value |
|---|---|
| Asset | "Car Concept" glTF sample model |
| Source | Khronos Group glTF-Sample-Assets repository, `Models/CarConcept` (https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept) |
| Creator | Eric Chadwick, for the Khronos 3D Commerce working group |
| Licence | Creative Commons Attribution 4.0 International (CC-BY-4.0). The licence **excludes logos and trademarks** |
| Allowed uses | Copy, adapt and use commercially, including in a portfolio demo, with attribution and a note of changes |
| Required attribution | "Car Concept" by Eric Chadwick / Khronos Group, CC-BY 4.0. Shown on this concept's page and here |
| Local path | `public/models/CarConcept.glb`; licence text copy in `public/models/LICENSE-CarConcept.md` |
| Delivery | Served from this project's own files. No runtime hotlink |

### Modifications made by Kodeaura7 (all at load time in `src/car.js`; the original file is untouched)
- Removed the Khronos / 3D Commerce marks: the tyre-sidewall colour and relief maps, the licence-plate texture and an emissive map shared by several materials. The plate now reads "VELORA GT" (fictional).
- Re-based the model so the lowest tyre vertex sits on the floor; centred it.
- Re-coloured paint, wheels, trim, seats and ambient light through the configurator; replaced the instrument cluster and navigation screens with live canvas drawings (`src/screens.js`).
- Wheels are spun about each tyre's own centre; the driver's door is hinged on its own axis. Added lamp glow, cabin lights and a mirror floor.
- Not shown as a brand: the model is presented as the fictional VELORA GT. It is a concept body, not a named production car.

## Code
| Item | Source | Licence |
|---|---|---|
| three (r187) incl. GLTFLoader, Reflector, OrbitControls | npm `three` | MIT |
| gsap | npm `gsap` | GreenSock standard licence (installed, not required by the scroll logic) |
| vite | npm `vite` | MIT |

## Everything else
- Studio lighting environment, floor, contact shadows: built at runtime, project-owned. No HDRI downloaded.
- Typography: system font stack. No web fonts fetched.
- Fallback stills and showcase images: rendered from this project's own scene.

## M5 page additions (2026-12-11)
- Body, interior and wheels on `m5.html` are the same licensed model as above, used as a **stand-in**. It is not a BMW model.
- Engine, door and button sounds are **synthesised in the browser** (WebAudio). No recordings, no BMW audio.
- Performance and equipment figures in the config panel come from public BMW pages listed in `src/m5/record.js` (`SOURCES`). BMW and M5 are trademarks of BMW AG and are used only to name the car being described.
- Route, physics, world and page code: written for this project.
