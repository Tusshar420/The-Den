# Local test report

Date: 13 December 2026. Package: Expressive Reel Studio, version 1.0.0.

## Passed
- 45 Python unit tests: mode parsing, identical Full HD floor, selected-profile loading, duration/input checks, safe non-overwrite, authorization checks, candidate accounting, over-budget rejection, video-second limits, draft/final distinctions, frame continuity, source evidence fields, captions, required character direction, contrast calculation and media-metadata checks.
- A fictional example storyboard passes structural validation, with its estimated-timing warning preserved. No narration or creative video was generated for that example.
- A locally generated 0.7-second synthetic test clip was inspected with FFprobe and decoded with FFmpeg: 1080 × 1920, 30 fps, H.264, yuv420p, AAC, 48 kHz. This validates the export-check utility, not artistic quality. The diagnostic clip is not included in the release.
- Browser smoke test in installed Chromium: initial Normal mode; Low/Normal/Best selection; topic insertion; Full HD retained in generated brief; downloadable brief name and content; no JavaScript page errors; no horizontal overflow at 390 px mobile width.
- Desktop and mobile selector screenshots were visually inspected. The final control contains the prompt, and the layout remains readable. The page was loaded as local HTML content for testing.
- Skill frontmatter name/description, referenced core paths, root-folder ZIP structure and archive integrity checked. No fonts, credentials, copied reference media or compiled Python cache files are bundled.

## Not performed / not established
- The Instagram reference was not playable or inspected. No style-match claim is supported.
- No installation, invocation or video creation inside the user's Claude account was tested.
- No external image, voice, music or video generation service was called.
- No end-to-end narrated creative video, lip-sync quality, emotional believability or measured token/cost saving was tested.
- Automated tests cannot validate visual beauty, factual truth, rights, human speech quality or subjective perfection. The local budget tool cannot intercept external tool calls or enforce a provider's bill.

Reproduce unit tests from the skill folder with:
```bash
python -m unittest discover -s tests -v
```
