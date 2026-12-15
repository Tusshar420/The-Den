# Editorial Avatar Reels — Claude skill

A reusable production skill for editorial, illustrated-presenter Reels and Shorts inspired by the screenshot supplied in this conversation. It covers the entire workflow, not just scriptwriting.

## What is included
- `SKILL.md`: the skill entry point.
- `references/`: art direction, character, voice, motion, brand adaptation, QA, and source notes.
- `templates/`: a brief, complete draft example, identity manifest, asset prompts, publishing copy guidance, and completion report.
- `scripts/`: a local environment check, specification validator, and subtitle exporter.
- `tests/`: automated tests for the utilities.
- `assets/reference-frame.webp`: cropped user-supplied screenshot for reference only; it is not a licensed production character or ready-made animation.

No paid-service credentials, voice recordings, generated host artwork, fonts, or final video are included. The skill is production guidance plus utilities, not an installed video-generation engine or a ready-to-run Remotion project.

## Install in Claude
Installation notes checked against Anthropic's official help on 13 December 2026; interfaces can change.

Enable code execution/file creation where your account requires it. In the current interface, open **Plugins**, choose **Add**, then **Upload plugin**, and select `editorial-avatar-reels.zip`. Accounts using the earlier layout can use **Customize → Skills → + → Create skill → Upload a skill**. Confirm the imported skill is enabled. Organization controls may restrict uploads.

Upload the ZIP as provided. It contains one top-level `editorial-avatar-reels` folder with `SKILL.md` inside. Do not upload the standalone Markdown file in place of the complete bundle when the supporting references and scripts are needed.

## Install in Claude Code
Unzip the folder into either:

```text
~/.claude/skills/editorial-avatar-reels/SKILL.md
```

for personal use, or:

```text
.claude/skills/editorial-avatar-reels/SKILL.md
```

inside the relevant project. Keep the supporting folders beside `SKILL.md`. Invoke the skill by name in your request; supported Claude Code versions also expose `/editorial-avatar-reels`.

## First-use prompt

Use the installed editorial-avatar-reels skill to create a 30-second, 9:16 reel about [TOPIC] for [AUDIENCE], in [LANGUAGE]. Use the attached screenshot as the visual reference and create an original, consistent illustrated host. Apply the editorial-tech preset unless I supply different brand rules. Write a strong but accurate hook, natural narration, readable captions, purposeful animation, restrained sound effects, and a short publishing description. Inspect your available tools, create and render the video when feasible, and provide the actual MP4 plus editable source. If a required service or asset is unavailable, deliver the best clearly labelled preview or production package and identify the missing dependency. Do not present a script or silent preview as a finished narrated video.

Replace the bracketed topic/audience/language and attach approved brand assets as needed. For a series, provide the same character manifest and approved host assets each time.

## Modes
**Full production** requires usable host artwork, voice/audio, an available renderer, and authorized access to any external services.

**Preview** means some visual animation can be rendered but essential final elements are missing. It must be labelled accordingly.

**Production package** means the story, exact design system, prompts, specification, and handoff are produced, but not the final media.

The skill tells Claude to identify which mode it can genuinely complete instead of pretending that a missing tool exists.

## Local utility checks
Python 3.10+ is sufficient; these scripts use only the standard library. Run from the extracted skill directory:

```bash
python scripts/preflight.py
python scripts/validate_spec.py templates/reel-spec.example.json
python scripts/build_srt.py templates/reel-spec.example.json /tmp/example.srt --allow-draft
python -m unittest discover -s tests -v
```

The subtitle example intentionally has draft timing. Without `--allow-draft`, the exporter refuses to present it as final. On Windows, use a writable local output path in place of `/tmp/example.srt`.

The preflight check does not install software, make web requests, inspect secrets, authenticate services, or confirm GPU/browser rendering. It only reports local executable availability and short version checks.

## Scope and limitations
The Instagram link could not be played in this build environment. Visual observations come from the supplied still. Voice style, music, duration, transitions, exact fonts, original hex colours, and lip sync are not verified. All technical targets and motion/audio treatments are proposed house standards, not recovered settings from the original reel.

The screenshot includes a product announcement. Its accuracy was not researched because this is a design-workflow task; it is not reused as a verified claim. The example script is a creative demonstration about structuring a reel, not a product announcement.

The bundle was structurally checked and its utility tests were run. It has not been imported or exercised inside the user's Claude account, and no end-to-end video render has been validated with it.

See `references/official-sources.md` for the documentation used.
