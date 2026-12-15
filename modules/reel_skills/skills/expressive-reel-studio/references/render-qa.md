# Rendering and quality gates

## Capability before output claims
Use a renderer available in the environment. A skill, HTML brief selector or Python validator does not provide an image model, TTS account or video-generation service. Remotion is a possible renderer for text/graphic-heavy scenes; an existing video editor or other deterministic compositor is equally acceptable. No paid renderer or provider is mandatory.

Preserve editable source and a reproducible asset ledger. Keep keys in environment/config secrets, never in a project file, narration text, source ZIP or chat output. Do not upload private assets to third parties without appropriate authorization.

## Export contract
Default portrait: 1080 × 1920, 9:16, square pixels, 30 fps. Explicit landscape: 1920 × 1080. MP4 containing H.264, yuv420p, and AAC/48 kHz audio when sound is intended. Start at CRF 18 for libx264, with 192 kb/s AAC. These are house defaults, not an Instagram specification or promise of identical bitrate across scenes. Check encoder availability before using an option.

Render vector/text layers natively at final size. A 720p render upscaled to 1080p does not create missing detail. Do not claim native Full HD source detail when assets were enlarged. Inspect important raster images at their actual displayed size; choose better assets when needed. All modes share this floor. Higher motion complexity or frame rate must not be inferred from 'Best'.

For known SDR projects, use a correctly managed Rec.709 pipeline. Tagging a file as Rec.709 does not convert misinterpreted HDR or sRGB content. Verify conversion with the selected renderer/editor; avoid simply applying metadata tags to unknown footage.

Run:
```bash
python scripts/validate_project.py work/project.json
python scripts/check_export.py final.mp4 --decode
```

The media check reports dimensions, nominal/average fps, codec, pixel format, square-pixel/rotation flags, duration and audio-stream properties. Optional decode detects reported decoding errors. It cannot certify perceived detail, constant frame rate, lips, subtitle accuracy, audio clarity, copyright, emotions or beauty. Its success is **technical preflight**, not final approval.

## Loudness inspection
When FFmpeg supports it, a measurement-only command is:
```bash
ffmpeg -hide_banner -i final.mp4 -vn -af loudnorm=I=-16:TP=-1:LRA=11:print_format=json -f null -
```
Read the filter's input measurements; do not treat its discarded output as a newly mastered deliverable. For two-pass normalization, apply the measured values and recheck the actual encoded file. Listen for pumping and over-compression. A nonzero audio stream is not proof of narration or music.

## Required review in all modes
1. Watch complete playback at normal speed, with sound; if the environment cannot, mark visual/audio review unperformed.
2. Check face, hands, proportions, gaze, costume, props, identity across cuts and any visible lip sync. Check generated text, anatomical claims and real-person representation.
3. Read all text at phone scale, verify Hindi shaping, safe placement, spelling, subtitle timing and adequate holds.
4. Verify speech pronunciation, pauses, sentence tails, sound balance, no clicks/clipping, and clean ending. Check mono where useful.
5. Confirm hook/payoff, claims/sources, approved brand assets and usage rights. No fabricated testimonials or before/after outcomes.
6. Inspect export metadata/decode, first/last frames and transitions; ensure no black gaps or accidental freeze frames.

Every check has `pass`, `fail`, or `unreviewed`, with evidence/notes. Do not convert unknown into pass. Mode caps apply to optional polish, not permission to ship known blocking defects. If defects cannot be fixed within authorized resources, disclose them and label the result appropriately. Do not award fabricated precision scores such as '99.9% perfect'.

## Delivery statuses
- `final`: media exists and all required relevant checks passed with actual review.
- `rendered-unreviewed`: file exists but required inspection remains incomplete.
- `preview`: temporary assets, draft timing or missing final sound remains.
- `production-package`: specifications/source exist but the intended final media does not.

Reference matching is separately `verified` or `unverified`; a beautiful independent concept is not a verified match. A technically valid file can still be only a preview.
