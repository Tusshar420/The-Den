# Expressive Reel Studio

A Claude skill for controlled, expressive short-video production, with selectable **Low / Normal / Best** effort. All modes retain a default **1080 × 1920, 30 fps** output contract. This package contains instructions, a mode selector and local validation/budget utilities—not a finished video, voice model or subscription.

## Reference status
The provided Instagram reel `Dg5EP5iSb2x` could not be played through the available access methods. Its actual visual style and sound have **not** been verified. This package implements the user's explicit production requirements independently; it does not claim an exact style match. See `REFERENCE-STATUS.md`.

## Install
Upload the complete `expressive-reel-studio.zip`, with its single `expressive-reel-studio/` root folder, using Claude's custom-skill upload. The documented current interface is Plugins → Add → Upload plugin. Accounts showing Customize can use Customize → Skills → + → Create skill → Upload a skill. Enable code execution/file creation where required. Interface labels and organization permissions can vary.

For Claude Code, place the folder in `.claude/skills/expressive-reel-studio/` inside a project or `~/.claude/skills/expressive-reel-studio/` for personal use. Use an explicit request naming the skill. Follow your environment's documented current skill controls.

## Choose a mode
Write `Mode: Low`, `Mode: Normal`, or `Mode: Best` in the brief. Missing mode defaults to Normal; capitalisation does not matter. The included `MODE-SELECTOR.html` is an optional local form that builds a copyable brief. It does not modify Claude's interface, connect an account or generate video.

| | Low | Normal | Best |
|---|---|---|---|
| Output | 1080 × 1920 / 30 fps | same | same |
| Typical shots per 30 s | 3–4 | 5–7 | 6–10 |
| Hook alternatives, maximum | 1 | 3 | 5 |
| Setups, maximum | 2 | 4 | 6 |
| Expressions / gestures, maximum | 3 / 3 | 5 / 5 | 8 / 8 |
| Optional refinement rounds | 1 | 2 | 3 |
| Planning prose ceiling | 700 words | 1,400 words | 2,400 words |
| Image candidates, maximum | 2 | 5 | 10 |
| Video candidates / requested seconds | 2 / 12 s | 5 / 35 s | 9 / 65 s |
| TTS requests, maximum | 2 | 3 | 4 |
| Generated music / SFX candidates | 0 / 0 | 1 / 2 | 1 / 4 |

Counts include submitted failures, unused takes and retries. These are configurable workflow ceilings for the entire project, not quotas, automatically scaling allowances or permission to spend money. Useful local animation can be much longer than the generated-video-seconds allowance. A long brief may require reuse or a separately authorized budget change.

Low saves work by reusing assets, choosing one direction, avoiding whole-video regeneration, keeping plans short and reading only the relevant skill material. It does **not** permit distorted faces, poor pronunciation, unsafe claims, missing readability checks or lower resolution. No exact percentage of token savings is promised. Model input/output tokens, external generation credits and render resources are different, and may not be exposed by the host. This skill does not directly select a Claude model or enforce provider billing.

## Prompt
```text
Use expressive-reel-studio.
Mode: Normal
Create a 30-second Hindi/Hinglish reel about [topic] for [audience].
Use the attached reference only for features you can actually inspect.
Keep Full HD 1080 × 1920, 30 fps, with cohesive colours, a meaningful hook,
natural speech and pauses, appropriate facial emotions and gestures,
clear captions and supportive background sound. Reuse approved assets.
Stay within the mode budget. Render and inspect when the necessary tools
are available; clearly label any preview or production package otherwise.
```

## Utilities
Python 3.10+; core scripts use only the standard library. Export inspection additionally requires FFprobe; optional decoding requires FFmpeg. No remote API, credential, font or generated character asset is bundled. Run from the skill directory:

```bash
python scripts/project.py init --mode Low --topic "One clear idea" --out work/project.json
python scripts/project.py profile --mode Low
python scripts/contrast.py '#202329' '#F7F3EA'
python scripts/validate_project.py work/project.json
python scripts/check_export.py final.mp4 --decode
python -m unittest discover -s tests -v
```

An initialized project is deliberately incomplete and does not pass final storyboard validation until filled. The example is marked as a fictional, independently proposed production plan with estimated timing; it is not a completed video or a verified reference analysis.

Before external generation, record genuine user authorization in the working project's `authorization` record, then reserve the candidate budget:
```bash
python scripts/project.py reserve work/project.json --kind image --units 1
python scripts/project.py reserve work/project.json --kind video --units 1 --seconds 6
```
Use total requested seconds across all video candidates in that reservation. Reservations are conservative; a submitted failed job still counts. The tool refuses unauthorized or over-budget reservations. It is a serial local ledger, not a concurrency-safe payment gateway or interceptor for external service calls. A tool called outside this workflow can bypass it.

## Related earlier skills
This is a standalone replacement for the **effort/production orchestration**, not a forced replacement for an approved style profile from another skill. Reuse only verified style profiles and approved assets from earlier work. Do not load both earlier skills in full, inherit unverified reel attributes or run duplicate production pipelines. Mode choice here controls detail/caps; explicit approved brand/source rules control the design.

## What is tested
See `TEST-REPORT.md` for actual local tests and limitations. Local unit tests and metadata checks cannot establish a visually attractive or emotionally convincing result. No upload to the user's Claude account, external paid video generation, reference playback or completed creative video is claimed.

## Sources and refresh
`SOURCES.md` records official technical documentation checked on 13 December 2026. Defaults for colours, acting, pauses and effort limits are original production choices, not extracted source facts or platform mandates. Recheck a provider's actual API and permissions before use.
