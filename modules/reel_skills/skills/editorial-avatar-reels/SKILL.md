---
name: editorial-avatar-reels
description: Create avatar-led Reels and Shorts with consistent characters, editorial design, Hindi/English narration, sound, captions, and animation. Use for explainers and reference-led videos.
---

# Editorial Avatar Reels

## Purpose
Produce original, repeatable vertical explainers with the visual discipline of an editorial motion-design studio. Coordinate story, typography, colour, character performance, narration, music, sound effects, captions, rendering, and inspection. Do not substitute a decorated slide deck for animation, or a script for a finished video.

This skill provides direction, specifications, templates, and checking utilities. It does not install a video generator, provide a TTS subscription, supply a voice, or guarantee access to a renderer. Use tools that actually exist in the current environment.

## When to use
Use for avatar-led Reels, Shorts, cartoon-presenter explainers, educational announcements, product explainers, and matching the visual language of an attached reel. Do not activate for an unrelated static document or a simple caption-only request.

## Read in this order
1. Always read `references/reference-and-visual-system.md`.
2. For a presenter, read `references/character-system.md`.
3. For spoken content, read `references/voice-and-sound.md`.
4. Before implementation, read `references/motion-and-production.md`.
5. Before delivery, read `references/quality-gates.md`.
6. For a branded request, read `references/brand-adaptation.md`.
7. For tool/API details and installation, consult `references/official-sources.md` and `README.md`.

Use `templates/brief.yaml` to resolve the brief, `templates/reel-spec.example.json` for the timeline, and `templates/character-manifest.example.json` for identity. Read `templates/spec-contract.md` before editing the JSON specification. `templates/prompt-library.md` contains asset-direction prompts, and `templates/delivery-report.md` defines honest completion reporting.

## Priorities
Explicit user instructions and supplied approved assets > established brand rules > verified source facts > this skill's defaults. Preserve exact supplied names, spellings, numbers, logos, and approved copy. Never silently add a medical claim, business offer, credential, date, or brand affiliation.

Do not ask a long questionnaire. Extract what is already known, state reasonable assumptions, and proceed. Ask only when missing information materially affects rights, safety, required content, or an explicitly requested approval. Never spend money, upload private assets externally, publish, or clone a voice without appropriate user authorization.

## Defaults, not claims about the reference
- Format: 1080 × 1920, 9:16, 30 fps, approximately 30 seconds.
- Language: follow the user's brief; otherwise conversational Hindi/Hinglish for an Indian audience, keeping natural English technical terms. Support English without redesigning the system.
- Style: `editorial-tech`, warm paper grid, charcoal cards, controlled lime highlights, a small red editorial accent, and an original illustrated host.
- Story: one promise, one explanation, one concrete takeaway, one CTA at most.
- Timing: typically 5–7 story beats; choose timing from actual narration rather than forcing every beat to equal length.
- Character: original adult illustrated presenter with visible eyes, clearly articulated hands, and restrained performance. Do not duplicate the reference creator's identity.
- Sound: clear conversational narration, optional low instrumental bed, sparse purposeful effects.
- Output: finished MP4 plus editable source when rendering is available; otherwise a clearly labelled production package or preview.

## Step 1 — Inspect the reference and evidence
Open supplied media directly. If a video is accessible, inspect the full sequence, keyframes, sound, pacing, caption timing, and character changes. If only a screenshot is accessible, identify only visible design features. Label music, voice, transitions, duration, frame rate, font identity, and lip sync as unknown. Never invent a frame-by-frame analysis from a still.

Use `assets/reference-frame.webp` as a visual reference only. It is a crop of the user's screenshot, not reusable character artwork or an endorsement. Ignore the platform play triangle, sound button, outer browser, social controls, and incidental UI. The screenshot's product-launch wording is unverified content and must not become a factual script without independent checking.

Write a short reference audit with three headings: **Observed**, **Proposed**, **Not verified**. Keep this audit separate from the creative brief.

For factual topics, maintain claim → source → date → scope records. Research current or specialized claims using primary sources when available. Distinguish a source's assertion from an independently established fact. If source access fails, avoid inventing facts; use a safe, explicitly bounded version or mark the content unresolved.

## Step 2 — Check the actual capabilities
Run `python scripts/preflight.py` where code execution is available. Then separately inspect available image, voice, transcription, and video tools; the script cannot discover account permissions or remote services.

Choose one honest mode:
- **Full production:** needed assets and audio exist or can be created with available authorized tools, and a renderer is operational. Render, inspect, and deliver.
- **Preview:** a renderer works but essential final assets or voice are missing. Render a clearly labelled animatic/motion preview and list missing pieces. Do not imply silent preview = narrated final.
- **Production package:** media creation or rendering is unavailable. Deliver the script, storyboard, prompts, timed draft, character and audio direction, source code if feasible, and precise missing inputs. Do not fabricate an MP4 link.

Use an existing supported renderer before adding another tool. Prefer Remotion for deterministic text-heavy compositions in a Node/React environment; a supported editor or another capable renderer is acceptable. Do not require a particular paid provider.

## Step 3 — Establish the story before decoration
Resolve topic, audience, objective, language, duration, CTA, brand, factual constraints, and available assets in `brief.yaml`.

Draft three short hook candidates internally and use the strongest accurate one. Do not expose a large brainstorm unless requested. Avoid unsupported urgency, fear, manufactured controversy, or promises of viral reach.

Write these separately:
- `script.spoken`: exactly what is said, written for the ear.
- Scene headlines and cards: concise visual summaries, not duplicate paragraphs.
- Captions: accurate spoken-language transcription, later aligned to final audio.
- Publishing description: a concise summary and CTA without extra unsupported claims.

Use one coherent example or comparison where it helps. End with a real takeaway, not merely “follow for more.” Protect brand and technical pronunciation. Treat duration estimates from word count as provisional.

## Step 4 — Lock the art direction
Choose one palette and record it, fonts, layout coordinates, spacing, card geometry, contrast pairs, illustration treatment, and transition vocabulary. Use the exact proposed tokens in the visual-system reference unless the user's brand overrides them.

Set a fixed safe region. Keep headings, captions, face, logo, CTA, and essential evidence away from app overlays. Platform layouts differ; these are conservative house margins, not an official guarantee of universal safety.

Create a three-frame style board when tooling permits: opening, information-rich middle, ending. This is an internal QA gate by default, not an unnecessary approval loop. Ask for approval only when requested or when the choice is materially unresolved.

Never use the same colour for decoration, warning, and positive outcome without a reason. Never place lime lettering on cream. Keep text as editable typeset layers, not baked into generated artwork. Confirm Hindi shaping and line breaks in the actual renderer.

## Step 5 — Lock the host identity
Create one `character-manifest.json` and one master character asset/rig. Define silhouette, face, hairstyle, complexion, outfit, outline, shading, proportions, eye shape, accessory rules, and hand construction. Fix these across scenes. Use an approved reference asset, not only a repeated text prompt, when the generation tool supports references.

Build reusable poses and expressions; reuse the same layered host instead of generating a different person for each scene. A seed alone does not guarantee identity consistency.

Synchronize meaningful gestures with words. Point to the actual visual target. Keep eyes or head directed toward the audience or the highlighted object. Avoid continuous bobbing, random waving, floating hands, changed sleeves, extra fingers, or expressions that contradict the subject.

Do not clone a real person's voice or represent a real person as speaking without appropriate permission. A supplied personal photo can be used only within the user's requested and authorized transformation. Do not infer or invent professional credentials from appearance.

## Step 6 — Produce and lock narration
Use an available authorized voice tool or a supplied recording. Keep an exact `voiceover.txt` and pronunciation dictionary. Make a short pronunciation check before a full paid generation when that service is authorized.

Keep the same narrator profile, provider/model settings, voice identity, and recording treatment across a series. Never hard-code a provider's unsupported control names or pretend all TTS engines use the same values.

Measure the actual voice file. Obtain word/phrase timestamps from the tool, alignment, or manual review. Correct transcription against what is audible, not what the draft was intended to say. Set `timing_status: confirmed` only after this step.

Adapt scene timings to the voice; do not aggressively speed up speech just to fit the template. For exact-duration jobs, shorten and rerecord copy or adjust natural pauses first. If audio is unavailable, keep timing `draft` and clearly label all estimated subtitles.

## Step 7 — Build the timeline
Represent the timeline with `reel-spec.json` using integer frame starts and lengths. The example is a draft demonstration, not a completed reel. Scene ranges are contiguous and half-open: `[start_frame, start_frame + duration_frames)`.

For every beat define narration, headline, hero object, presenter pose, entrance/hold/exit, focal point, sound cues, and relevant source IDs. Preserve readable hold time after animation settles. A decorative progress bar must never masquerade as a measured result.

Drive deterministic animation from frames/time in the selected renderer. For Remotion, use `useCurrentFrame()` and frame-based values, not CSS animations, `setTimeout`, `Date.now`, or unseeded randomness. Use local assets, wait for font/media loading, and pin compatible dependencies in the actual project's lockfile.

Match movement to meaning: a comparison aligns; a mechanism assembles; an important term is revealed; a process progresses. Change composition when the story changes, not to satisfy a constant-effects quota.

Use true phoneme/viseme timing when available. Otherwise use restrained gesture-led narration, or identify a limited mouth-flap preview as approximate. Do not claim frame-accurate lip sync from a looping mouth animation.

## Step 8 — Mix and caption
Follow the audio reference's house targets, measured on the finished mix. Narration wins over music and effects. Use licensed/authorized assets and record provenance. Do not extract another creator's song from the reference.

Burn in readable phrase captions and also export a clean SRT. Use one or two lines; break on natural phrases and preserve Devanagari grapheme clusters. Avoid a new highlight on every syllable. Displayed explanatory labels may paraphrase; accessibility subtitles must reflect the speech.

Run `python scripts/build_srt.py reel-spec.json captions.srt` only after confirmed timing. For an explicitly requested animatic, `--allow-draft` writes a visibly named draft SRT and warns about unverified timing.

## Step 9 — Render and inspect
Run `python scripts/validate_spec.py reel-spec.json` before rendering. This validates structure, timing, identifiers, and contrast declarations; it does not certify visual quality, factual correctness, consent, or audio alignment.

Use `references/quality-gates.md` for manual and technical checks. Inspect first/middle/last frames, every transition boundary, caption changes, and the full playback with sound. Also inspect a phone-sized view and audio on a phone speaker. Record checks as passed, failed, or not checked; never fabricate scores, playback, or measurements.

Correct failures and rerender the affected output. Keep an editable source project and dependency lockfile. Render an H.264/AAC MP4 unless the brief requires another format. A suggested master target is 1080 × 1920 at 30 fps; use the actual selected export specification consistently.

## Step 10 — Deliver actual files
Use `templates/delivery-report.md` to report mode and limitations. Provide only files that exist:
- Final MP4, or explicitly named preview MP4.
- Editable project/source bundle and dependency instructions.
- Voiceover text; audio stem when permitted and available.
- Final SRT or clearly labelled draft SRT.
- Cover still, publishing description, asset/source ledger, and QA report.

For planning-only jobs, deliver the requested plan without manufacturing unused code or media. For a video-production request, do not stop at a script when the environment can actually render.

## Anti-patterns
No invisible final-file placeholders. No copied creator avatar. No stolen reference audio. No repeated approval requests for ordinary choices. No random colour changes. No generic clip-art substitute for a defined character. No generated text inside image assets. No false launch claims, artificial scarcity, fabricated testimonials, or guaranteed medical outcomes. No promise of perfection, virality, or future background delivery. No claim that installing this skill alone provides image/video/voice services.
