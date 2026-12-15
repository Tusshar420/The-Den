"""
Built-in engine for the "editorial-avatar-reels" skill: topic -> finished narrated reel, with no paid service.

  1. plan    - the AI writes a short story as scenes of fixed visual types (PLAN_RULES below)
  2. voice   - each spoken line is recorded on its own (Soundbox's free Kokoro voice, else the Mac voice)
  3. timing  - scene and caption timing come from the measured voice clips (never guessed)
  4. render  - engine/template.html is filled with the plan and rendered frame by frame (engine/render.mjs)
  5. mix     - voice on top, music ducked under it, sparse effects, -14 LUFS; captions.srt; cover.png

No Den imports: everything this needs is passed in, so it can be run and tested on its own.
"""

from __future__ import annotations

import array
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any, Callable, Optional

ENGINE = Path(__file__).resolve().parent / "engine"
FPS = 30
LEAD, GAP_IN, GAP_SC, TAIL = 0.35, 0.20, 0.45, 1.6
TYPES = ("hook", "versus", "headline", "boxes", "statement", "compare", "example", "takeaway", "checklist")
SOUNDBOX_VOICES = {"Hindi": "hf_alpha", "English": "af_heart"}
MAC_VOICES = {"Hindi": ["Lekha"], "English": ["Rishi", "Aman", "Samantha"]}


class EngineError(RuntimeError):
    pass


PLAN_RULES = """You write one short vertical explainer reel (Instagram Reels / YouTube Shorts) for an illustrated presenter
named Ira, in the "editorial avatar reels" style: one promise, one explanation, one concrete example, one takeaway.

Return ONLY JSON:
{"title": "...", "caption": "post text, 2-4 short lines, no extra claims", "hashtags": ["5 to 8 tags without #"],
 "kicker": "2-3 word series label shown at the top", "signoff": "short sign-off shown at the very end",
 "scenes": [ {"type": "...", "lines": ["spoken line", "..."], "step": {"n": "01", "label": "1-2 words"}, ...fields} ]}

Rules
- 5 to 7 scenes, 9 to 14 spoken lines in total (about 30 seconds). Each line is one breath: at most 9 words / 55 characters.
- Lines are written for the ear, natural and conversational. They are also the captions, so no stage directions.
- Language: {language}. For Hindi write natural Hinglish IN DEVANAGARI SCRIPT ONLY (English words spelt in Devanagari,
  e.g. "रील", "आइडिया"); digits are fine. For English write plain simple English.
- Never invent statistics, studies, prices, dates, brands or medical/financial promises. The only numbers allowed are
  everyday arithmetic you can check, shown in the example scene's "note" (e.g. "50 × 365 = 18,250").
- No fear, fake urgency or "follow for more". The last scene states the real takeaway.
- On-screen text is short (fields below have hard limits) and summarises; it does not repeat whole lines.
- "step" is optional: use it on the 3-4 scenes that are the numbered parts of the idea ("01".."04"), nowhere else.

Scene types and their fields (all text fields short):
- hook: label (<=20 chars), big (a number or 1 short word), unit (<=10 chars), pill (<=12 chars). First scene, 1-2 lines.
- versus: question (<=26 chars), wrong (<=14 chars), right (<=14 chars). 2 lines: the wrong idea, then the right one.
- headline: big (<=12 chars), sub (<=22 chars), highlight (<=14 chars). 1-2 lines.
- boxes: title (<=16 chars), items: 2-4 items (<=10 chars each). The boxes appear on the 2nd line.
- statement: label (<=20 chars), text (<=50 chars), icon: "question" or "none". 1-2 lines.
- compare: label (<=24 chars), bad_title (<=12 chars, e.g. "10 points"), good_title (<=12 chars, e.g. "1 point"). 2 lines.
- example: label (<=24 chars), vague (<=16 chars), concrete (<=28 chars), value (a number, optional), prefix (e.g. "₹"),
  suffix, value_label (<=14 chars), note (the arithmetic, <=24 chars). 2 lines; the number counts up on the 2nd line.
- takeaway: label (<=20 chars), text (<=50 chars), tag (<=12 chars). 1-2 lines.
- checklist: title (<=22 chars), highlight (<=14 chars), items: 2-4 (<=10 chars each). LAST scene, 2 lines; the boxes tick on
  the last line, so the last line names the items in order.
"""


# ----------------------------------------------------------------- plan

def plan_prompt(topic: str, language: str, notes: str = "", avoid: Optional[list[str]] = None) -> tuple[str, str]:
    system = PLAN_RULES.replace("{language}", language)
    user = f"Topic: {topic.strip()}\nLanguage: {language}\n"
    if notes.strip():
        user += f"Owner's notes: {notes.strip()}\n"
    if avoid:
        user += "Already made (do not repeat these titles or angles): " + "; ".join(avoid[:20]) + "\n"
    return system, user


def _s(x: Any, n: int) -> str:
    """Text clipped to n characters at a whole word (never mid-word)."""
    t = re.sub(r"\s+", " ", str(x or "")).strip()
    if len(t) <= n:
        return t
    cut = t[:n + 1].rsplit(" ", 1)[0]
    return (cut if len(cut) >= n // 2 else t[:n]).rstrip(" ,;:-")


def clean_plan(raw: dict[str, Any]) -> dict[str, Any]:
    """The AI's plan made safe: known scene types only, text clipped, at least 3 scenes with lines."""
    if not isinstance(raw, dict):
        raise EngineError("The AI didn't return a plan")
    scenes = []
    for sc in raw.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        t = sc.get("type") if sc.get("type") in TYPES else "statement"
        lines = [_s(l, 90) for l in (sc.get("lines") or []) if _s(l, 90)][:3]
        if not lines:
            continue
        out: dict[str, Any] = {"type": t, "lines": lines}
        for k, n in (("label", 30), ("big", 14), ("unit", 14), ("pill", 16), ("question", 34), ("wrong", 24), ("right", 24),
                     ("sub", 30), ("highlight", 18), ("title", 26), ("text", 60), ("icon", 10), ("bad_title", 16),
                     ("good_title", 16), ("vague", 22), ("concrete", 34), ("prefix", 3), ("suffix", 6), ("value_label", 18),
                     ("note", 30), ("tag", 16)):
            if sc.get(k) not in (None, ""):
                out[k] = _s(sc[k], n)
        if t in ("boxes", "checklist"):
            out["items"] = [_s(i, 14) for i in (sc.get("items") or []) if _s(i, 14)][:4] or ["—", "—"]
        if t == "example" and sc.get("value") not in (None, ""):
            try:
                out["value"] = float(str(sc["value"]).replace(",", ""))
            except ValueError:
                out.pop("value", None)
        st = sc.get("step")
        if isinstance(st, dict) and st.get("n"):
            out["step"] = {"n": _s(st.get("n"), 3), "label": _s(st.get("label"), 14)}
        scenes.append(out)
    if len(scenes) < 3:
        raise EngineError("The AI's plan was too short - try again")
    return {"title": _s(raw.get("title"), 120) or "Untitled reel", "caption": str(raw.get("caption") or "")[:1500],
            "hashtags": [_s(h, 40).lstrip("#") for h in (raw.get("hashtags") or []) if _s(h, 40)][:10],
            "kicker": _s(raw.get("kicker"), 28), "signoff": _s(raw.get("signoff"), 40), "scenes": scenes[:8]}


# ----------------------------------------------------------------- tools

def find_ffmpeg() -> Optional[str]:
    for p in (shutil.which("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
        if p and Path(p).is_file():
            return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def find_node() -> Optional[str]:
    for p in (shutil.which("node"), "/opt/homebrew/bin/node", "/usr/local/bin/node"):
        if p and Path(p).is_file():
            return p
    return None


def find_chrome() -> Optional[str]:
    home = Path.home()
    pats = [str(home / "Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-mac-*/chrome-headless-shell"),
            str(home / "Library/Caches/ms-playwright/chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium"),
            str(home / ".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell")]
    for pat in pats:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
              shutil.which("google-chrome") or "", shutil.which("chromium") or ""):
        if p and Path(p).is_file():
            return p
    return None


def readiness(soundbox_url: str) -> dict[str, Any]:
    return {"ffmpeg": bool(find_ffmpeg()), "node": bool(find_node()), "chrome": bool(find_chrome()),
            "soundbox": soundbox_up(soundbox_url), "mac_voice": sys.platform == "darwin" and bool(shutil.which("say"))}


def soundbox_up(url: str) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/models", timeout=2):
            return True
    except Exception:
        return False


def _dur(ffprobe: str, p: Path) -> float:
    out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True, timeout=60).stdout.strip()
    return float(out or 0)


# ----------------------------------------------------------------- voice

def record_line(text: str, language: str, out: Path, ffmpeg: str, soundbox_url: str) -> str:
    """One spoken line -> out (mono 48 kHz WAV, silence trimmed). Returns which voice was used."""
    raw = out.with_suffix(".raw.wav")
    used = ""
    voice = SOUNDBOX_VOICES.get(language, "af_heart")
    body = json.dumps({"model": "audiocpp-kokoro", "voice": voice, "input": text, "response_format": "wav", "speed": 1.0}).encode()
    try:
        req = urllib.request.Request(soundbox_url.rstrip("/") + "/v1/audio/speech", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as r:
            audio = r.read()
        if audio.startswith(b"RIFF") and len(audio) > 2000:
            raw.write_bytes(audio)
            used = f"Soundbox Kokoro ({voice})"
    except (urllib.error.URLError, TimeoutError, OSError):
        pass
    if not used and sys.platform == "darwin" and shutil.which("say"):
        have = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=20).stdout
        name = next((v for v in MAC_VOICES.get(language, ["Samantha"]) if re.search(rf"^{v}\s", have, re.M)), None)
        aiff = out.with_suffix(".aiff")
        subprocess.run(["say"] + (["-v", name] if name else []) + ["-o", str(aiff), text], check=True, timeout=120)
        subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(aiff), str(raw)], check=True, timeout=120)
        aiff.unlink(missing_ok=True)
        used = f"Mac voice ({name or 'default'})"
    if not used:
        raise EngineError("No voice available: open the Soundbox app (free) or use a Mac")
    trim = "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(raw), "-af", trim, "-ar", "48000", "-ac", "1", str(out)], check=True, timeout=120)
    raw.unlink(missing_ok=True)
    return used


# ----------------------------------------------------------------- timing

def _poses(scenes: list[dict[str, Any]]) -> None:
    """Gesture per spoken line: changes only on a line, points at the card it talks about."""
    n_sc = len(scenes)
    for si, sc in enumerate(scenes):
        for li, ln in enumerate(sc["lines_t"]):
            q = ln["text"].rstrip().endswith("?")
            if si == 0 and li == 0:
                pose, gaze, expr = "open", "camera", "curious"
            elif q:
                pose, gaze, expr = "rest", "camera", "curious"
            elif li == 0:
                pose, gaze, expr = "point", "panel", "smile"
            elif sc["type"] in ("boxes", "headline"):
                pose, gaze, expr = "count", "panel", "smile"
            elif sc["type"] in ("example", "takeaway") or (si == n_sc - 1):
                pose, gaze, expr = ("point", "panel", "warm") if si == n_sc - 1 else ("open", "camera", "warm")
            else:
                pose, gaze, expr = "point", "panel", "warm"
            ln.update(pose=pose, gaze=gaze, expr=expr)


def build_spec(plan: dict[str, Any], clips: list[Path], ffprobe: str, language: str) -> dict[str, Any]:
    t = LEAD
    k = 0
    phrases: list[dict[str, Any]] = []
    scenes = [dict(s) for s in plan["scenes"]]
    for si, sc in enumerate(scenes):
        if si:
            t += GAP_SC - GAP_IN
        sc["_start_s"] = t
        sc["lines_t"] = []
        for text in sc["lines"]:
            d = _dur(ffprobe, clips[k])
            p = {"id": f"p{k + 1:02d}", "scene": si, "text": text, "audio": clips[k].name,
                 "start_frame": round(t * FPS), "duration_frames": max(1, round(d * FPS))}
            phrases.append(p)
            sc["lines_t"].append(p)
            t += d + GAP_IN
            k += 1
    total = math.ceil((t - GAP_IN + TAIL) * FPS)
    for si, sc in enumerate(scenes):
        sc["start_frame"] = 0 if si == 0 else round((sc["_start_s"] - 0.25) * FPS)
    for si, sc in enumerate(scenes):
        nxt = scenes[si + 1]["start_frame"] if si + 1 < len(scenes) else total
        sc["duration_frames"] = nxt - sc["start_frame"]
        L = sc["lines_t"]
        sc["lines_start"] = L[0]["start_frame"]
        sc["lines_end"] = L[-1]["start_frame"] + L[-1]["duration_frames"]
        sc["reveal"] = L[1]["start_frame"] if len(L) > 1 else L[0]["start_frame"] + L[0]["duration_frames"] // 2
        if sc["type"] == "checklist":
            n = len(sc.get("items") or [])
            last = L[-1]
            sc["ticks"] = [last["start_frame"] + 2 + round(j * last["duration_frames"] * 0.8 / max(1, n)) for j in range(n)]
        del sc["_start_s"]
    _poses(scenes)
    for sc in scenes:
        sc.pop("lines_t")
    env = [0.0] * total
    for p, clip in zip(phrases, clips):
        with wave.open(str(clip)) as w:
            sr, a = w.getframerate(), array.array("h", w.readframes(w.getnframes()))
        hop = sr // FPS
        for i in range(p["duration_frames"]):
            seg = a[i * hop:(i + 1) * hop]
            if not seg or p["start_frame"] + i >= total:
                break
            env[p["start_frame"] + i] = math.sqrt(sum(x * x for x in seg) / len(seg)) / 32768
    m = max(env) or 1
    env = [round(min(1, e / m * 1.6), 3) for e in env]
    return {"format": {"width": 1080, "height": 1920, "fps": FPS, "duration_frames": total},
            "timing_status": "confirmed", "timing_basis": "measured per-line voice clips (phrase level)",
            "locale": "en-IN", "language": language, "kicker": plan.get("kicker", ""), "signoff": plan.get("signoff", ""),
            "scenes": scenes, "phrases": phrases, "mouth_envelope": env}


def sfx_cues(spec: dict[str, Any]) -> list[tuple[str, int, float]]:
    cues: list[tuple[str, int, float]] = []
    for i, sc in enumerate(spec["scenes"]):
        if i:
            cues.append(("whoosh.wav", sc["start_frame"], -14))
        a, R = sc["lines_start"], sc["reveal"]
        if sc["type"] == "boxes":
            cues += [("knock.wav", R + j * 9, -8) for j in range(len(sc.get("items") or []))]
        elif sc["type"] == "versus":
            cues.append(("tick.wav", a + 16, -14))
        elif sc["type"] == "example":
            cues.append(("tick.wav", a + 26, -14))
        elif sc["type"] == "checklist":
            cues += [("tick.wav", f, -12) for f in sc.get("ticks", [])]
    last = spec["scenes"][-1]
    cues.append(("chime.wav", last["lines_end"] + 8, -16))
    return cues


def write_srt(spec: dict[str, Any], path: Path) -> None:
    def ts(f: int) -> str:
        s = f / FPS
        return f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d},{int(round((s % 1) * 1000)) % 1000:03d}"
    out = [f"{i}\n{ts(p['start_frame'])} --> {ts(p['start_frame'] + p['duration_frames'] + 4)}\n{p['text']}\n"
           for i, p in enumerate(spec["phrases"], 1)]
    path.write_text("\n".join(out), encoding="utf-8")


# ----------------------------------------------------------------- make

def make(work: Path, plan: dict[str, Any], language: str, soundbox_url: str,
         progress: Callable[[str, float], None] = lambda m, p: None, cancelled: Callable[[], bool] = lambda: False) -> dict[str, Any]:
    """Build the whole reel inside `work`. Returns {"video", "cover", "srt", "seconds", "voice"}."""
    ffmpeg, node, chrome = find_ffmpeg(), find_node(), find_chrome()
    if not (ffmpeg and node and chrome):
        miss = [n for n, ok in (("FFmpeg", ffmpeg), ("Node.js", node), ("Chrome or Chromium", chrome)) if not ok]
        raise EngineError("Missing on this computer: " + ", ".join(miss))
    ffprobe = str(Path(ffmpeg).with_name("ffprobe")) if Path(ffmpeg).with_name("ffprobe").exists() else (shutil.which("ffprobe") or "ffprobe")
    work.mkdir(parents=True, exist_ok=True)
    (work / "voice").mkdir(exist_ok=True)
    (work / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [l for sc in plan["scenes"] for l in sc["lines"]]
    clips, voices = [], set()
    for i, line in enumerate(lines):
        if cancelled():
            raise EngineError("Stopped")
        progress(f"Recording line {i + 1} of {len(lines)}…", 0.15 + 0.2 * i / len(lines))
        c = work / "voice" / f"{i + 1:02d}.wav"
        voices.add(record_line(line, language, c, ffmpeg, soundbox_url))
        clips.append(c)
    (work / "voiceover.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    spec = build_spec(plan, clips, ffprobe, language)
    (work / "reel-spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (work / "spec.js").write_text("window.SPEC=" + json.dumps(spec, ensure_ascii=False) + ";", encoding="utf-8")
    shutil.copy(ENGINE / "template.html", work / "index.html")
    shutil.copy(ENGINE / "character-manifest.json", work / "character-manifest.json")
    # render
    progress("Animating Ira and the cards…", 0.38)
    silent = work / "video_silent.mp4"
    proc = subprocess.Popen([node, str(ENGINE / "render.mjs"), str(work), "video", str(silent), chrome, ffmpeg],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    N = spec["format"]["duration_frames"]
    for line in proc.stdout:  # type: ignore[union-attr]
        if cancelled():
            proc.kill()
            raise EngineError("Stopped")
        m = re.match(r"PROGRESS (\d+)/", line)
        if m:
            progress(f"Animating… frame {m.group(1)} of {N}", 0.38 + 0.47 * int(m.group(1)) / N)
    err = proc.stderr.read() if proc.stderr else ""  # type: ignore[union-attr]
    if proc.wait() != 0 or not silent.exists():
        raise EngineError("The animation didn't render: " + (err.strip()[-300:] or "unknown problem"))
    # mix
    progress("Mixing voice, music and sound effects…", 0.88)
    T = N / FPS
    aud = ENGINE / "audio"
    args, fl, vo = [], [], []
    for i, (p, c) in enumerate(zip(spec["phrases"], clips)):
        args += ["-i", str(c)]
        ms = round(p["start_frame"] / FPS * 1000)
        fl.append(f"[{i}]aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[v{i}]")
        vo.append(f"[v{i}]")
    n = len(clips)
    fl.append(f"{''.join(vo)}amix=inputs={n}:normalize=0,apad=whole_dur={T},atrim=0:{T},asplit=2[vo][sc]")
    args += ["-stream_loop", "-1", "-i", str(aud / "bed.flac")]
    fl.append(f"[{n}]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{T},volume=-17dB,afade=t=in:d=0.6,afade=t=out:st={max(0, T - 1.8)}:d=1.8[mu]")
    fl.append("[mu][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[mud]")
    cues = sfx_cues(spec)
    fx = []
    for j, (f, frame, g) in enumerate(cues):
        args += ["-i", str(aud / f)]
        k = n + 1 + j
        ms = round(frame / FPS * 1000)
        fl.append(f"[{k}]aformat=sample_rates=48000:channel_layouts=stereo,volume={g}dB,adelay={ms}|{ms}[x{k}]")
        fx.append(f"[x{k}]")
    fl.append(f"{''.join(fx)}amix=inputs={len(fx)}:normalize=0[fx]")
    fl.append(f"[vo][mud][fx]amix=inputs=3:normalize=0,atrim=0:{T},loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[out]")
    mix = work / "mix.wav"
    subprocess.run([ffmpeg, "-v", "error", "-y", *args, "-filter_complex", ";".join(fl), "-map", "[out]", "-c:a", "pcm_s16le", str(mix)],
                   check=True, timeout=600)
    final = work / "final.mp4"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(silent), "-i", str(mix), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(final)], check=True, timeout=600)
    sc1 = spec["scenes"][min(1, len(spec["scenes"]) - 1)]
    cover_t = min(T - 0.5, (sc1["reveal"] + 45) / FPS)
    subprocess.run([ffmpeg, "-v", "error", "-y", "-ss", f"{cover_t:.2f}", "-i", str(final), "-frames:v", "1", str(work / "cover.png")],
                   check=True, timeout=120)
    write_srt(spec, work / "captions.srt")
    json.dump([{"file": f, "frame": fr, "gain_db": g} for f, fr, g in cues], open(work / "sfx-cues.json", "w"), indent=1)
    silent.unlink(missing_ok=True)
    return {"video": final, "cover": work / "cover.png", "srt": work / "captions.srt", "seconds": round(T, 1),
            "voice": ", ".join(sorted(voices))}
