# Visual system: attractive by coherence, not decoration

## Source priority
User's exact request and approved brand assets > verified reference observations > chosen production defaults. A verified reference may be photographic, flat graphic, 2D, 3D, product-led or entirely character-free. Do not force one medium. Never redraw an official supplied logo. Do not import Saatvik or any other brand by default.

## Proposed palettes, not source measurements
Choose one. Do not show all alternatives in Low. Use a dominant neutral, one main supporting colour, one restrained accent, and consistent text roles. Allocate roughly 70/20/10 of visual emphasis as a starting art-direction heuristic, not a scientific rule.

| Palette | Background | Ink | Support | Accent | Text on support |
|---|---|---|---|---|---|
| Warm editorial | `#F7F3EA` | `#202329` | `#165B57` | `#C3543D` | `#FFFFFF` |
| Midnight / amber | `#101A2C` | `#F5F7FA` | `#27364B` | `#FFCA73` | `#F5F7FA` |
| Clean / botanical | `#FAFCF8` | `#173A30` | `#DDE9DC` | `#B85327` | `#173A30` |
| Plum / peach | `#F8F0EB` | `#302338` | `#644477` | `#EDB28E` | `#FFFFFF` |

Accent does not automatically mean text. Check each actual text/background pair with `scripts/contrast.py`. Use at least 4.5:1 for ordinary text as an accessibility-informed house floor; full accessibility compliance is not established by this alone. Check the worst background under animated text; add a solid plate when needed. Never rely on colour alone for meaning.

## Typography and composition
Use installed, tested fonts. Noto Sans Devanagari is a possible Hindi substitute when licensed and available; do not bundle fonts or assume availability. Keep Hindi vowel marks, conjuncts and natural phrase breaks intact. Verify shaping in the final renderer. Retain user-approved spelling. Use no more than two complementary font families.

Starting 1080 × 1920 scale: headline 76–96 px, body/card 48–58 px, captions 54–64 px, small nonessential label 34–40 px. These are starting points; inspect actual readability at phone size. Make dense copy shorter instead of shrinking essential text. Keep subtitles within two lines and avoid covering the face, hands or demonstration.

Provisional essential-content region: x=80–900; y=180–1560. Full-bleed scenery may extend outside. This is a conservative design assumption, not an official Instagram safe zone. Check current publishing overlays and cropping. Keep one primary visual focus per shot; text, face and background must not all shout.

## Identity and craft
Create one master manifest: age band where relevant, face shape, eye shape/colour, brow geometry, hair silhouette, complexion/material, body proportions, outfit/palette, accessories, hand style, voice ID, reference asset IDs, pose limits and forbidden changes. Use an actual master asset or rig when supported, not only a repeated prompt. A fixed seed is not an identity guarantee.

For personified objects, fix geometry and material before adding eyes/mouth. For educational anatomy, preserve anatomy; do not add false structures for emotional effect. Keep acting distinct from medical or scientific claims.

Fix light direction, exposure, white balance and depth treatment between shots. Avoid muddy shadows, clipping highlights, excessive bloom, saturated skin, dirty gradients, fake blur and sharpening halos. Use texture at a scale that survives compression; keep important edges clear. Do not add 3D, lens blur or 'cinematic' grading to a flat reference unless specifically requested.

Check face/hands, perspective, floor contact, shadow attachment, prop continuity, garment edges, eye direction and highlight consistency. 'Best' means more inspection and nuance, not guaranteed flawless generation.
