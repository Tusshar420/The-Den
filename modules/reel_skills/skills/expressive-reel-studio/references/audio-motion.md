# Motion and audio direction

## Story rhythm
Use the opening seconds for a clear promise or action, not a long branding bumper. Show enough context to understand the question. Resolve the promise inside the video; do not hide essential information behind an unnecessary follow-up. Do not invent urgency, scarcity, danger or guaranteed results.

Treat shot counts as guides. Let comprehension and performance dictate holds. Change framing or visual state when the thought changes. Avoid random zooms every second, excessive whooshes, vibrating text and transitions that hide the point. Include one useful visual contrast or reveal rather than many unrelated animations.

## Animation specifications
Record timings in seconds for draft discussion, then integer frames for implementation. At 30 fps, 0.2 seconds is 6 frames. Proposed motion starts: 6–10 frames for a concise text entrance; 10–18 frames for a gentle gesture settle; 8–14 frames for a restrained transition. Adapt to the reference and actual speech; these are not universal prescriptions.

Keep transitions intentional: cut for a new thought, match movement when continuity helps, short dissolve for a softened change. Use at most two or three related transition types in one short reel. Preserve readable holds after entrances. Limit camera movement so the subject, text and background remain legible. Use meaningful scale change, not fake handheld movement on every shot.

For deterministic motion graphics, drive the scene with the renderer's frame clock. In Remotion use `useCurrentFrame()` and frame-based interpolation, not CSS timers, wall-clock time or unseeded random motion. Check installed version APIs rather than guessing. For generated footage, define one coherent action per bounded shot and inspect its start/end identity before generating the next.

## Sound layers
Separate narration/dialogue, music, environment and intentional SFX. A fictional scene may use a room tone; a graphic explainer may not need one. Do not add irrelevant birds, keyboard sounds or cinematic booms as generic 'detail'. Use sound to support cause and effect, emphasis and transitions.

Default to an instrumental music bed when appropriate; no competing vocals. Start by keeping music roughly 18–24 dB below speech during dialogue, then adjust by ear. This is a relative starting mix decision, not a standalone loudness target or guarantee of intelligibility. Dip or briefly remove music before an important reveal when helpful. Sound effects should not mask consonants, feel louder than the story or fire on every caption word.

Proposed final-mix target: about -16 LUFS integrated, tolerating roughly -18 to -14 according to the piece; true peak at or below -1 dBTP. These are chosen production targets, not Instagram requirements. Measure the encoded output if tooling permits and inspect audible clarity; a silent or barely audible file can have a valid audio stream. Mono phone playback must remain intelligible. End music and ambience cleanly; preserve an appropriate tail without abrupt cutoff.

Use rights-cleared assets and record source, permission/license scope, attribution, creator and asset ID. No reference soundtrack ripping. Do not invent download links or licenses. New generated music/effects also consume the mode's authorized budget. Existing licensed assets should be reused when suitable.

## Captions
Caption the actual final speech, not the earlier draft. Use natural phrase chunks, correct names and punctuation. Avoid splitting Hindi combining marks or highlighting partial graphemes. Keep visual headlines separate from verbatim subtitles. Use one stable caption system with at most one accent. Review start/end alignment, overlaps, rapid flashes and reading time. Deliver SRT or VTT when produced; do not claim an estimated timing file is final aligned captions.
