"""
Reel renderer: turns one written reel (a cast and a list of scenes) into a vertical 1080x1920 MP4.

Drawn with Pillow, joined by FFmpeg:
  * characters - "drawn" ones (blob, cat, bear, bunny, robot, with an accessory) are drawn here: they
    blink, show moods and their mouth opens with the voice. "ai" ones are a picture (PNG with a
    see-through background) that bounces and squashes while it talks.
  * backgrounds - a colour per scene, or a picture per scene (AI-painted) that slowly pans.
  * captions - "big" (word by word, current word highlighted), "simple" (plain box) or "none".
  * voice - from `voice_fn(text, character, out_path)` (the module passes AI voices); without one,
    the computer's own voice (macOS `say`, Windows SAPI); with none, silence timed by word count.
    Every line is evened out in loudness so all voices sound equally clear.

No Den imports: this file can be run and tested on its own.
"""

from __future__ import annotations

import array
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any, Callable, Optional

W, H, FPS = 1080, 1920, 24
RATE = 24000
GAP = 0.3             # silence after each line, seconds
MOODS = ("happy", "surprised", "thinking", "sad", "angry", "excited")
SPECIES = ("blob", "cat", "bear", "bunny", "robot")
ACCESSORIES = ("none", "glasses", "hat", "bow", "crown")
MOVES = ("auto", "still", "sway", "nod", "lean", "hop", "shake", "walk_in")
SHOTS = ("both", "solo", "close")   # both characters / only the speaker / close-up of the speaker
CAPTIONS = ("big", "simple", "none")
MAC_VOICES = ("Samantha", "Daniel", "Rishi", "Karen", "Moira", "Tessa")
NARRATOR = "narrator"
CHAR_W, CHAR_H = 460, 620
SPRITE_W, SPRITE_H = 500, 880   # AI pictures are tall and thin, so they get more height to show the face
OY = 50               # room above the body for ears, hats and antennas


class RenderError(RuntimeError):
    pass


# ------------------------------------------------------------------ tools

def find_ffmpeg(configured: str = "") -> Optional[str]:
    """The FFmpeg to use: the configured path, one on PATH or in the usual places, else the copy
    bundled with the imageio-ffmpeg package."""
    for p in (configured, shutil.which("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg",
              r"C:\ffmpeg\bin\ffmpeg.exe"):
        if p and Path(p).is_file():
            return str(p)
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def voice_engine() -> str:
    if sys.platform == "darwin" and shutil.which("say"):
        return "mac"
    if sys.platform == "win32" and shutil.which("powershell"):
        return "windows"
    return ""


def mac_voices() -> list[str]:
    try:
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return []
    names = [re.split(r"\s{2,}", line.strip())[0] for line in out.splitlines() if line.strip()]
    good = [n for n in names if "(Premium)" in n or "(Enhanced)" in n]
    return good + [n for n in MAC_VOICES if n in names] or names[:4]


DEVANAGARI_FONTS = ("/System/Library/Fonts/Kohinoor.ttc", "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
                    "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc", r"C:\Windows\Fonts\Nirmala.ttc",
                    r"C:\Windows\Fonts\NirmalaB.ttf", r"C:\Windows\Fonts\mangalb.ttf",
                    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf")


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text or "")


def _font(size: int, text: str = ""):
    from PIL import ImageFont
    if has_devanagari(text):
        for p in DEVANAGARI_FONTS:
            if Path(p).is_file():
                try:
                    return ImageFont.truetype(p, size, index=3 if p.endswith("Kohinoor.ttc") else 0)
                except OSError:
                    continue
    for p in ("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Black.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
              r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\seguibl.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


# ------------------------------------------------------------------ voice

def system_voice(text: str, voice: str, out: Path, speed: float = 1.0) -> Optional[Path]:
    """The computer's own voice into an audio file. None when there is none or it fails."""
    engine = voice_engine()
    try:
        if engine == "mac":
            out = out.with_suffix(".aiff")
            cmd = ["say", "-o", str(out), "-r", str(int(175 * speed))] + (["-v", voice] if voice else []) + ["--", text]
            subprocess.run(cmd, check=True, capture_output=True, timeout=120)
            return out
        if engine == "windows":
            out = out.with_suffix(".wav")
            ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                  "if ($env:DEN_REEL_VOICE) { try { $s.SelectVoice($env:DEN_REEL_VOICE) } catch {} }; "
                  f"$s.Rate = {int(round((speed - 1) * 10))}; "
                  "$s.SetOutputToWaveFile($env:DEN_REEL_OUT); $s.Speak($env:DEN_REEL_TEXT); $s.Dispose()")
            env = {**os.environ, "DEN_REEL_OUT": str(out), "DEN_REEL_TEXT": text, "DEN_REEL_VOICE": voice or ""}
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True, timeout=120, env=env)
            return out
    except Exception:
        return None
    return None


def default_voice_fn(text: str, char: Optional[dict[str, Any]], out: Path, speed: float = 1.0) -> Optional[Path]:
    voice = ((char or {}).get("voice") or {})
    name = voice.get("voice") if voice.get("engine") in ("mac", "windows") else ""
    return system_voice(text, name or "", out, speed)


def to_clean_wav(src: Path, dst: Path, ffmpeg: str) -> Optional[Path]:
    """Any audio file -> mono 24 kHz 16-bit WAV with even loudness (so every voice is equally clear)."""
    try:
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(src), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ac", "1", "-ar", str(RATE), "-sample_fmt", "s16", str(dst)], check=True, capture_output=True, timeout=120)
        return dst
    except Exception:
        return None


def read_wav(path: Optional[Path]) -> array.array:
    if not path:
        return array.array("h")
    with wave.open(str(path), "rb") as w:
        data = array.array("h", w.readframes(w.getnframes()))
    if sys.byteorder == "big":
        data.byteswap()
    return data


def squeeze_silence(samples: array.array, keep: float = 0.16, edge: float = 0.05) -> array.array:
    """Cut the quiet bits: no silence at the start or end, and every pause inside shortened to `keep` seconds,
    so a line sounds lively and the reel doesn't drag."""
    step = RATE // 50                       # 20 ms blocks
    blocks = [samples[i:i + step] for i in range(0, len(samples), step)]
    if not blocks:
        return samples
    levels = [math.sqrt(sum(s * s for s in b[::3]) / max(1, len(b[::3]))) for b in blocks]
    loud = max(levels) or 1.0
    quiet = [lv < loud * 0.03 for lv in levels]   # about -30 dB below the loudest part
    try:
        first = quiet.index(False)
        last = len(quiet) - 1 - quiet[::-1].index(False)
    except ValueError:
        return array.array("h")
    out = array.array("h", bytes(2 * int(RATE * edge)))
    run: list[array.array] = []
    keep_blocks = max(1, int(keep * 50))
    for b, q in zip(blocks[first:last + 1], quiet[first:last + 1]):
        if q:
            run.append(b)
            continue
        for r in run[:keep_blocks]:
            out.extend(r)
        run = []
        out.extend(b)
    return out


def loudness(samples: array.array) -> list[float]:
    """Per-frame loudness 0..1, used to open the mouth while the voice is speaking."""
    step = RATE // FPS
    out = []
    peak = 1.0
    for i in range(0, len(samples), step):
        chunk = samples[i:i + step][::4]
        if not chunk:
            break
        v = math.sqrt(sum(s * s for s in chunk) / len(chunk))
        out.append(v)
        peak = max(peak, v)
    return [min(1.0, v / (peak * 0.55)) for v in out]


# ------------------------------------------------------------------ drawing helpers

def hex_rgb(h: Any, default=(80, 120, 220)) -> tuple[int, int, int]:
    h = str(h or "").strip().lstrip("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", h):
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    return default


def shade(c, k: float):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def draw_character(char: dict[str, Any], mood: str = "happy", mouth: float = 0.0, blink: bool = False, look: int = 0):
    """One drawn cartoon character, at 2x then shrunk so the edges are smooth. mouth: 0 closed .. 1 wide open."""
    from PIL import Image, ImageDraw
    s = 2
    species = char.get("species") if char.get("species") in SPECIES else "blob"
    acc = char.get("accessory") if char.get("accessory") in ACCESSORIES else "none"
    img = Image.new("RGBA", (CHAR_W * s, CHAR_H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    body = hex_rgb(char.get("color"), (255, 181, 71))
    line = shade(body, 0.45)
    light = shade(body, 1.18)
    ow = 9 * s
    cx = CHAR_W * s // 2

    def Y(v):
        return (v + OY) * s

    def X(v):
        return cx + v * s

    # shadow and feet
    d.ellipse([X(-150), Y(520), X(150), Y(552)], fill=(0, 0, 0, 55))
    for fx in (-85, 85):
        d.ellipse([X(fx - 55), Y(480), X(fx + 55), Y(540)], fill=shade(body, 0.75), outline=line, width=ow)
    # ears / antenna behind the head
    if species == "cat":
        for side in (-1, 1):
            d.polygon([(X(side * 175), Y(190)), (X(side * 120), Y(20)), (X(side * 40), Y(100))], fill=body, outline=line, width=ow)
            d.polygon([(X(side * 145), Y(160)), (X(side * 118), Y(65)), (X(side * 72), Y(112))], fill=(255, 150, 170))
    elif species == "bear":
        for side in (-1, 1):
            d.ellipse([X(side * 145 - 62), Y(45), X(side * 145 + 62), Y(169)], fill=body, outline=line, width=ow)
            d.ellipse([X(side * 145 - 30), Y(78), X(side * 145 + 30), Y(138)], fill=light)
    elif species == "bunny":
        for side in (-1, 1):
            d.ellipse([X(side * 95 - 40), Y(-48), X(side * 95 + 40), Y(170)], fill=body, outline=line, width=ow)
            d.ellipse([X(side * 95 - 18), Y(-20), X(side * 95 + 18), Y(140)], fill=(255, 160, 180))
    elif species == "robot":
        d.line([X(0), Y(95), X(0), Y(20)], fill=line, width=12 * s)
        d.ellipse([X(-24), Y(-6), X(24), Y(42)], fill=(255, 84, 112), outline=line, width=6 * s)
    # arms
    lift = {"excited": -90, "surprised": -60, "angry": -10, "sad": 40}.get(mood, 0)
    for side in (-1, 1):
        x0 = X(side * 190)
        hx, hy = x0 + side * 70 * s, Y(380 + lift)
        d.line([x0, Y(330), hx, hy], fill=line, width=22 * s)
        d.ellipse([hx - 26 * s, hy - 26 * s, hx + 26 * s, hy + 26 * s], fill=body, outline=line, width=ow)
    # body and belly
    if species == "robot":
        d.rounded_rectangle([X(-195), Y(90), X(195), Y(520)], 70 * s, fill=body, outline=line, width=ow)
        d.rounded_rectangle([X(-110), Y(395), X(110), Y(490)], 20 * s, fill=light, outline=line, width=5 * s)
        for i, c in enumerate(((255, 84, 112), (255, 214, 64), (111, 207, 151))):
            d.ellipse([X(-75 + i * 55 - 14), Y(428), X(-75 + i * 55 + 14), Y(456)], fill=c)
    else:
        d.ellipse([X(-200), Y(70), X(200), Y(520)], fill=body, outline=line, width=ow)
        d.ellipse([X(-120), Y(300), X(120), Y(480)], fill=light)
    # eyes and eyebrows
    ey = Y(225)
    for side in (-1, 1):
        ex = X(side * 78)
        r = (64 if mood == "surprised" else 56) * s
        if blink:
            d.line([ex - r, ey, ex + r, ey], fill=(30, 30, 40), width=10 * s)
        elif species == "robot":
            d.rounded_rectangle([ex - r, ey - r * 0.8, ex + r, ey + r * 0.8], 16 * s, fill=(230, 248, 255), outline=line, width=6 * s)
            px = ex + look * 14 * s
            d.rounded_rectangle([px - 20 * s, ey - 20 * s, px + 20 * s, ey + 20 * s], 6 * s, fill=(25, 25, 35))
        else:
            d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=(255, 255, 255), outline=line, width=6 * s)
            pr = 24 * s
            px = ex + look * 14 * s
            py = ey + (-14 * s if mood == "thinking" else 6 * s)
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(25, 25, 35))
            d.ellipse([px - 8 * s, py - 14 * s, px + 4 * s, py - 2 * s], fill=(255, 255, 255))
        by = ey - 82 * s
        tilt = {"angry": 22, "sad": -20, "surprised": 0, "thinking": 12 * side}.get(mood, -6)
        raise_ = -18 if mood in ("surprised", "excited") else 0
        inner, outer = ex - side * 40 * s, ex + side * 40 * s
        d.line([inner, by + (tilt + raise_) * s, outer, by + raise_ * s], fill=line, width=12 * s)
    # cheeks, snout, nose, whiskers
    for side in (-1, 1):
        d.ellipse([X(side * 135 - 30), Y(300), X(side * 135 + 30), Y(330)], fill=(255, 120, 140, 110))
    if species == "bear":
        d.ellipse([X(-80), Y(290), X(80), Y(400)], fill=light, outline=line, width=5 * s)
        d.ellipse([X(-22), Y(296), X(22), Y(322)], fill=(40, 25, 25))
    elif species in ("cat", "bunny"):
        d.polygon([(X(-16), Y(298)), (X(16), Y(298)), (X(0), Y(316))], fill=(255, 120, 150))
        if species == "cat":
            for side in (-1, 1):
                for dy in (-14, 10):
                    d.line([X(side * 60), Y(320 + dy // 2), X(side * 175), Y(305 + dy)], fill=line, width=5 * s)
    # mouth
    my = Y(345)
    if mouth > 0.12:
        h = int((22 + 70 * mouth) * s)
        wdt = int((60 + 25 * mouth) * s)
        d.ellipse([cx - wdt, my - h // 2, cx + wdt, my + h // 2], fill=(70, 20, 30), outline=line, width=6 * s)
        d.ellipse([cx - wdt // 2, my + h // 2 - int(h * 0.45), cx + wdt // 2, my + h // 2 - 4 * s], fill=(235, 90, 110))
    elif mood in ("sad", "angry"):
        d.arc([X(-55), my, X(55), my + 60 * s], 200, 340, fill=line, width=10 * s)
    elif mood == "surprised":
        d.ellipse([X(-22), my - 22 * s, X(22), my + 22 * s], fill=(70, 20, 30), outline=line, width=6 * s)
    else:
        d.arc([X(-65), my - 50 * s, X(65), my + 30 * s], 20, 160, fill=line, width=10 * s)
    # accessory on top
    if acc == "glasses":
        for side in (-1, 1):
            d.ellipse([X(side * 78 - 72), Y(225 - 72), X(side * 78 + 72), Y(225 + 72)], outline=(30, 30, 40), width=10 * s)
        d.line([X(-8), Y(220), X(8), Y(220)], fill=(30, 30, 40), width=10 * s)
    elif acc == "hat":
        d.ellipse([X(-150), Y(70), X(150), Y(118)], fill=(40, 40, 52), outline=(20, 20, 28), width=5 * s)
        d.rectangle([X(-90), Y(-40), X(90), Y(95)], fill=(40, 40, 52))
        d.rectangle([X(-90), Y(50), X(90), Y(80)], fill=(255, 84, 112))
    elif acc == "bow":
        bx, by = X(120), Y(105)
        d.polygon([(bx, by), (bx - 70 * s, by - 45 * s), (bx - 70 * s, by + 45 * s)], fill=(255, 84, 140), outline=line, width=4 * s)
        d.polygon([(bx, by), (bx + 70 * s, by - 45 * s), (bx + 70 * s, by + 45 * s)], fill=(255, 84, 140), outline=line, width=4 * s)
        d.ellipse([bx - 20 * s, by - 20 * s, bx + 20 * s, by + 20 * s], fill=(255, 120, 170), outline=line, width=4 * s)
    elif acc == "crown":
        base = Y(95)
        pts = [(X(-100), base), (X(-100), Y(10)), (X(-50), Y(55)), (X(0), Y(0)), (X(50), Y(55)), (X(100), Y(10)), (X(100), base)]
        d.polygon(pts, fill=(255, 205, 60), outline=(170, 120, 20), width=5 * s)
    return img.resize((CHAR_W, CHAR_H), Image.LANCZOS)


def load_sprite(path: Path, zoom: float = 1.0):
    """An AI character picture, trimmed to what's visible and fitted into the character slot."""
    from PIL import Image
    try:
        img = Image.open(path).convert("RGBA")
    except Exception as e:
        raise RenderError(f"Couldn't open a character picture: {e}")
    box = img.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
    if box:
        img = img.crop(box)
    k = min(SPRITE_W / img.width, SPRITE_H / img.height) * zoom
    return img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))), Image.LANCZOS)


def wrap(text: str, font, max_w: int) -> list[list[str]]:
    lines, cur = [], []
    for word in text.split():
        trial = " ".join(cur + [word])
        if cur and font.getlength(trial) > max_w:
            lines.append(cur)
            cur = [word]
        else:
            cur.append(word)
    if cur:
        lines.append(cur)
    return lines


def caption_layer(text: str, active: int, style: str = "big", title: bool = False):
    """The caption: "big" = large words, the `active` one in yellow; "simple" = plain text in a dark box."""
    from PIL import Image, ImageDraw
    size = (92 if title else 74) if style == "big" else 52
    font = _font(size, text)
    maxw = W - 160
    lines = wrap(text, font, maxw)
    while len(lines) > 5 and size > 44:
        size -= 6
        font = _font(size, text)
        lines = wrap(text, font, maxw)
    lh = int(size * 1.25)
    img = Image.new("RGBA", (W, lh * len(lines) + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if style == "simple":
        widest = max(font.getlength(" ".join(w)) for w in lines)
        d.rounded_rectangle([(W - widest) / 2 - 36, 6, (W + widest) / 2 + 36, lh * len(lines) + 46], 28, fill=(10, 14, 20, 175))
    idx = 0
    space = font.getlength(" ")
    for li, words in enumerate(lines):
        x = (W - font.getlength(" ".join(words))) / 2
        y = 26 + li * lh
        for w in words:
            if style == "big":
                fill = (255, 214, 64) if idx == active else (255, 255, 255)
                d.text((x, y), w, font=font, fill=fill, stroke_width=9, stroke_fill=(20, 20, 30))
            else:
                d.text((x, y), w, font=font, fill=(255, 255, 255))
            x += font.getlength(w) + space
            idx += 1
    return img


def colour_background(color, seed: int):
    from PIL import Image, ImageDraw
    top = hex_rgb(color, (90, 140, 255))
    bottom = shade(top, 0.55)
    img = Image.new("RGB", (W, H), top)
    d = ImageDraw.Draw(img)
    for y in range(0, H, 8):
        t = y / H
        d.rectangle([0, y, W, y + 8], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    rnd = random.Random(seed)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    for _ in range(14):
        r = rnd.randint(20, 110)
        x, y = rnd.randint(0, W), rnd.randint(0, H)
        od.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, rnd.randint(14, 34)))
    od.rounded_rectangle([60, H - 330, W - 60, H - 300], 15, fill=(0, 0, 0, 40))   # floor
    img.paste(over, (0, 0), over)
    return img


PAN = 1.1


def picture_background(path: Path):
    """An AI-painted scene, scaled to cover the frame with room to pan, and a soft shade at the top for the captions."""
    from PIL import Image, ImageDraw
    try:
        img = Image.open(path).convert("RGB")
    except Exception as e:
        raise RenderError(f"Couldn't open a background picture: {e}")
    tw, th = int(W * PAN), int(H * PAN)
    k = max(tw / img.width, th / img.height)
    img = img.resize((int(img.width * k) + 1, int(img.height * k) + 1), Image.LANCZOS)
    left, top = (img.width - tw) // 2, (img.height - th) // 2
    img = img.crop((left, top, left + tw, top + th))
    shadev = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(shadev)
    for y in range(0, int(th * 0.4), 6):
        d.rectangle([0, y, tw, y + 6], fill=(0, 0, 0, int(110 * (1 - y / (th * 0.4)))))
    img.paste(shadev, (0, 0), shadev)
    return img


# ------------------------------------------------------------------ the reel

def _strip_emoji(text: str) -> str:
    return re.sub(r"[^\u0000-\uFFFF]|[\u2600-\u27BF\uFE0F]", "", text)


def clean_char(c: Any, i: int = 0) -> dict[str, Any]:
    c = c if isinstance(c, dict) else {}
    kind = "ai" if c.get("kind") == "ai" and c.get("image") else "drawn"
    voice = c.get("voice") if isinstance(c.get("voice"), dict) else {}
    return {"id": str(c.get("id") or f"c{i}"), "name": str(c.get("name") or f"Char {i + 1}")[:24], "kind": kind,
            "species": c.get("species") if c.get("species") in SPECIES else "blob",
            "accessory": c.get("accessory") if c.get("accessory") in ACCESSORIES else "none",
            "color": "#%02X%02X%02X" % hex_rgb(c.get("color"), (255, 181, 71)), "image": str(c.get("image") or ""),
            "voice": {"engine": str(voice.get("engine") or ""), "voice": str(voice.get("voice") or "")[:60],
                      "style": str(voice.get("style") or "")[:300], "gender": str(voice.get("gender") or "")[:10],
                      "tone": str(voice.get("tone") or "")[:20], "lang": str(voice.get("lang") or "")[:20],
                      "age": str(voice.get("age") or "")[:10]},
            "face": clean_face(c.get("face")), "expressions": clean_expressions(c.get("expressions")),
            "talk": c["talk"] if re.fullmatch(r"chars/[\w-]{1,80}\.png", str(c.get("talk") or "")) else ""}


def clean_expressions(ex: Any) -> dict[str, Any]:
    """Other faces of an AI character: mood -> its own picture (and where that picture's mouth and eyes are)."""
    out = {}
    for mood, e in (ex.items() if isinstance(ex, dict) else []):
        if mood in MOODS and isinstance(e, dict) and re.fullmatch(r"chars/[\w-]{1,80}\.png", str(e.get("image") or "")):
            out[mood] = {"image": e["image"], "face": clean_face(e.get("face"))}
    return out


def _box(b: Any) -> Optional[list[float]]:
    try:
        l, t, r, bt = (float(v) for v in b)
    except (TypeError, ValueError):
        return None
    if not (0 <= l < r <= 1 and 0 <= t < bt <= 1) or (r - l) > 0.6 or (bt - t) > 0.4:
        return None
    return [round(l, 4), round(t, 4), round(r, 4), round(bt, 4)]


def clean_face(f: Any) -> Optional[dict[str, Any]]:
    """Where an AI picture's mouth and eyes are (fractions of the trimmed picture), so it can talk and blink."""
    if not isinstance(f, dict):
        return None
    mouth = _box(f.get("mouth"))
    if not mouth:
        return None
    eyes = [e for e in (_box(x) for x in (f.get("eyes") or [])[:2]) if e]
    return {"mouth": mouth, "eyes": eyes, "skin": "#%02X%02X%02X" % hex_rgb(f.get("skin"), (240, 190, 150))}


def _skin_near(img, boxes: list[tuple[int, int, int, int]], fallback) -> tuple[int, int, int]:
    """The usual skin colour in a few small areas of the picture (outlines and see-through bits left out)."""
    px = []
    for l, t, r, b in boxes:
        l, t, r, b = max(0, l), max(0, t), min(img.width, r), min(img.height, b)
        if r - l < 2 or b - t < 2:
            continue
        for p in img.crop((l, t, r, b)).getdata():
            if p[3] > 200 and (p[0] * 299 + p[1] * 587 + p[2] * 114) / 1000 > 70:
                px.append(p)
    if len(px) < 12:
        return fallback
    return tuple(sorted(c[k] for c in px)[len(px) // 2] for k in range(3))


def merge_talk(base_path: Path, talk_path: Path, face: dict[str, Any], out_path: Path) -> bool:
    """Make the "mouth open" picture of an AI character: the AI repaints the whole character with its mouth open, which
    can shift or change it a little, so only the area around the mouth is taken from that picture - lined up with the
    original - and blended onto the original. Everything else stays exactly the same, so switching between the two
    while it talks looks like real lip-sync. False if the two pictures don't line up well enough."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    base = Image.open(base_path).convert("RGBA")
    talk = Image.open(talk_path).convert("RGBA")
    if talk.size != base.size:
        talk = talk.resize(base.size, Image.LANCZOS)
    W_, H_ = base.size
    box = base.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
    if not box or not face or not face.get("mouth"):
        return False
    bx0, by0, bx1, by1 = box
    m = face["mouth"]
    l, t = bx0 + m[0] * (bx1 - bx0), by0 + m[1] * (by1 - by0)
    r, b = bx0 + m[2] * (bx1 - bx0), by0 + m[3] * (by1 - by0)
    mw, mh = max(8.0, r - l), max(6.0, b - t)
    L, R = int(max(0, l - 0.7 * mw)), int(min(W_, r + 0.7 * mw))
    T, B = int(max(0, t - 0.8 * mh)), int(min(H_, b + 1.3 * mh))
    if R - L < 16 or B - T < 16:
        return False

    def grey(img):
        a = np.asarray(img, dtype=np.float32)
        return (a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114) * (a[..., 3] / 255.0)
    ga, gb = grey(base), grey(talk)
    ref = ga[T:B, L:R]
    keep = np.ones_like(ref, dtype=bool)          # compare around the mouth, not the mouth itself (that is meant to differ)
    il, it_, ir, ib = int(l - L - 0.2 * mw), int(t - T - 0.3 * mh), int(r - L + 0.2 * mw), int(b - T + 0.9 * mh)
    keep[max(0, it_):max(0, ib), max(0, il):max(0, ir)] = False
    if keep.sum() < 50:
        return False
    S = max(4, int(W_ * 0.05))

    def err(dx, dy):
        if T + dy < 0 or L + dx < 0 or B + dy > H_ or R + dx > W_:
            return 1e9
        return float(np.abs(gb[T + dy:B + dy, L + dx:R + dx] - ref)[keep].mean())
    best = min((err(dx, dy), dx, dy) for dy in range(-S, S + 1, 3) for dx in range(-S, S + 1, 3))
    best = min((err(best[1] + x, best[2] + y), best[1] + x, best[2] + y) for y in (-2, -1, 0, 1, 2) for x in (-2, -1, 0, 1, 2))
    if best[0] > 30:
        return False
    _, dx, dy = best
    patch = talk.crop((L + dx, T + dy, R + dx, B + dy))
    mask = Image.new("L", (R - L, B - T), 0)
    pad = int(min(R - L, B - T) * 0.14)
    ImageDraw.Draw(mask).ellipse((pad, pad, R - L - pad, B - T - pad), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(2, pad * 0.7)))
    region = base.crop((L, T, R, B))
    mixed = Image.composite(patch, region, mask)
    mixed.putalpha(region.getchannel("A"))       # keep the outline exactly as it was
    out = base.copy()
    out.paste(mixed, (L, T))
    out.save(out_path)
    return True


def face_frame(src, face: dict[str, Any], level: int, blink: bool):
    """The AI character with its mouth open (level 0 = as drawn, 1..3 = more open) and, if `blink`, its eyes shut.
    Everything is drawn 4x bigger and shrunk, so the edges stay smooth."""
    from PIL import Image, ImageDraw, ImageFilter
    if level <= 0 and not blink:
        return src
    img = src.copy()
    W_, H_ = img.size
    fb = hex_rgb(face.get("skin"), (240, 190, 150))
    S = 4

    def patch(box, draw_fn, base):
        l, t, r, b = box
        pw, ph = r - l, b - t
        layer = Image.new("RGBA", (pw * S, ph * S), base + (0,))   # see-through skin, so soft edges don't go grey
        draw_fn(layer, ImageDraw.Draw(layer))
        layer = layer.resize((pw, ph), Image.LANCZOS)
        img.alpha_composite(layer, (l, t))

    if blink:
        for e in face.get("eyes") or []:
            l, t, r, b = int(e[0] * W_), int(e[1] * H_), int(e[2] * W_), int(e[3] * H_)
            w, h = r - l, b - t
            skin = _skin_near(img, [(l, t - int(h * 0.45), r, t - int(h * 0.08)), (l - int(w * 0.3), t, l - 2, b)], fb)
            box = (l - int(w * 0.16), t - int(h * 0.2), r + int(w * 0.16), b + int(h * 0.2))

            def lid(layer, d, w=w, h=h, skin=skin, box=box):
                bw, bh = (box[2] - box[0]) * S, (box[3] - box[1]) * S
                mask = Image.new("L", layer.size, 0)
                ImageDraw.Draw(mask).ellipse([0, 0, bw - 1, bh - 1], fill=255)
                mask = mask.filter(ImageFilter.GaussianBlur(S * 1.2))
                layer.paste(Image.new("RGBA", layer.size, skin + (255,)), (0, 0), mask)
                y = bh * 0.55
                d.arc([bw * 0.14, y - bh * 0.32, bw * 0.86, y + bh * 0.2], 15, 165, fill=(45, 28, 28, 255), width=max(S * 2, int(h * S * 0.11)))
            patch(box, lid, skin)

    if level > 0:
        m = face["mouth"]
        l, t, r, b = int(m[0] * W_), int(m[1] * H_), int(m[2] * W_), int(m[3] * H_)
        w, h = max(4, r - l), max(2, b - t)
        cx, cy = (l + r) / 2, (t + b) / 2
        skin = _skin_near(img, [(l - int(w * 0.45), t, l - int(w * 0.08), b), (r + int(w * 0.08), t, r + int(w * 0.45), b),
                                (l + int(w * 0.2), t - int(h * 1.4), r - int(w * 0.2), t - int(h * 0.5))], fb)
        ow = w * (0.72 + 0.08 * level)
        oh = w * (0.17, 0.29, 0.41)[level - 1]
        cover_w, cover_h = w * 1.25, max(h * 2.0, oh + h * 1.2)
        box = (int(cx - cover_w / 2), int(cy - cover_h / 2), int(cx + cover_w / 2) + 1, int(cy + cover_h / 2) + 1)

        def mouth(layer, d):
            bw, bh = layer.size
            ox, oy = (cx - box[0]) * S, (cy - box[1]) * S
            mask = Image.new("L", layer.size, 0)
            ImageDraw.Draw(mask).ellipse([0, 0, bw - 1, bh - 1], fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur(S * 1.5))
            layer.paste(Image.new("RGBA", layer.size, skin + (255,)), (0, 0), mask)
            hw, hh = ow * S / 2, oh * S / 2
            shape = [ox - hw, oy - hh * 0.7, ox + hw, oy + hh * 1.3]
            inner = Image.new("RGBA", layer.size, (0, 0, 0, 0))
            di = ImageDraw.Draw(inner)
            di.ellipse(shape, fill=(92, 26, 34, 255))
            di.ellipse([ox - hw * 0.62, oy + hh * 0.35, ox + hw * 0.62, oy + hh * 1.6], fill=(226, 110, 120, 255))   # tongue
            if level >= 2:
                di.rectangle([ox - hw, oy - hh * 0.7, ox + hw, oy - hh * 0.7 + hh * 0.42], fill=(250, 250, 246, 255))  # teeth
            clip = Image.new("L", layer.size, 0)
            ImageDraw.Draw(clip).ellipse(shape, fill=255)
            layer.paste(inner, (0, 0), clip)
            d.ellipse(shape, outline=(52, 26, 26, 255), width=max(S * 2, int(w * S * 0.05)))
        patch(box, mouth, skin)
    return img


def clean_frame(fr: Any) -> dict[str, Any]:
    """How a line's characters are framed: size (x0.4 to x2.5), sideways and up/down shift in video pixels."""
    fr = fr if isinstance(fr, dict) else {}

    def num(k, lo, hi, d):
        try:
            return max(lo, min(hi, float(fr.get(k, d))))
        except (TypeError, ValueError):
            return d
    return {"size": round(num("size", 0.4, 2.5, 1.0), 2), "x": int(num("x", -500, 500, 0)), "y": int(num("y", -900, 900, 0))}


def clean_reel(reel: dict[str, Any]) -> dict[str, Any]:
    """Make a reel safe to render: known moods, sane colours, at most 2 characters, no emoji in spoken lines."""
    raw = reel.get("cast") or reel.get("characters") or []
    cast = [clean_char(c, i) for i, c in enumerate([c for c in raw if isinstance(c, dict)][:2])] \
        or [clean_char({"name": "Buddy", "color": "#FFB547"})]
    scenes = []
    for sc in (reel.get("scenes") or [])[:16]:
        if not isinstance(sc, dict):
            continue
        line = re.sub(r"\s+", " ", _strip_emoji(str(sc.get("line") or ""))).strip()[:300]
        if not line:
            continue
        spk = sc.get("speaker", 0)
        if spk != NARRATOR:
            try:
                spk = max(0, min(len(cast) - 1, int(spk)))
            except (TypeError, ValueError):
                spk = 0
        scenes.append({"speaker": spk, "line": line, "mood": sc.get("mood") if sc.get("mood") in MOODS else "happy",
                       "bg": "#%02X%02X%02X" % hex_rgb(sc.get("bg"), (90, 140, 255)),
                       "setting": str(sc.get("setting") or "")[:200], "bg_image": str(sc.get("bg_image") or ""),
                       "shot": sc.get("shot") if sc.get("shot") in SHOTS else "both", "frame": clean_frame(sc.get("frame")),
                       "move": sc.get("move") if sc.get("move") in MOVES else "auto"})
    if not scenes:
        raise RenderError("This reel has no lines to say")
    look = reel.get("look") if isinstance(reel.get("look"), dict) else {}
    try:
        speed = max(0.75, min(1.25, float(look.get("speed") or 1.0)))
    except (TypeError, ValueError):
        speed = 1.0
    look = {"captions": look.get("captions") if look.get("captions") in CAPTIONS else "big", "speed": speed,
            "background": "ai" if look.get("background") == "ai" else "colors"}
    return {**reel, "cast": cast, "scenes": scenes, "look": look}


VoiceFn = Callable[[str, Optional[dict[str, Any]], Path, float], Optional[Path]]


def _ease(x: float) -> float:
    return 0.0 if x <= 0 else 1.0 if x >= 1 else x * x * (3 - 2 * x)


def motion(kind: str, mood: str, t: float, loud: float, talking: bool, side: int, seed: float):
    """How a character's body moves at `t` seconds into a line: (dx, dy, angle, sx, sy).
    `side` is +1 when the middle of the screen is to its right. Angles turn around the feet."""
    dx = dy = angle = 0.0
    sx, sy = 1.0, 1.0 + 0.008 * math.sin(2 * math.pi * t / 3.2 + seed)   # breathing
    if not talking:   # listening: a small nod now and then, a slow sway
        p = (t + seed) % 2.6
        if p < 0.5:
            dy += 6 * math.sin(math.pi * p / 0.5)
        angle += 0.8 * math.sin(2 * math.pi * t / 4 + seed)
        return dx, dy, angle, sx, sy
    if kind == "auto":
        kind = {"happy": "sway", "surprised": "jump", "thinking": "tilt", "sad": "slump", "angry": "shake",
                "excited": "hop"}.get(mood, "sway")
    two_pi = 2 * math.pi
    if kind == "sway":
        angle += 2.2 * math.sin(two_pi * t / 2.2 + seed)
    elif kind == "nod":
        dy += 10 * max(0.0, math.sin(two_pi * t * 1.7)) * min(1.0, 0.4 + loud * 2)
        angle += 0.6 * math.sin(two_pi * t / 2.5)
    elif kind == "lean":
        e = _ease(t / 0.45)
        angle -= 4.5 * e * side
        dx += 18 * e * side
    elif kind == "hop":
        p = (t % 0.62) / 0.62
        dy -= 46 * math.sin(math.pi * p)
        if p < 0.12 or p > 0.92:   # squash on landing
            sx, sy = sx * 1.04, sy * 0.95
    elif kind == "shake":
        dx += 9 * math.sin(two_pi * t * 5.5) * min(1.0, 0.3 + loud * 1.5)
        angle -= 2.5 * side * _ease(t / 0.3)
    elif kind == "walk_in":
        e = _ease(t / 0.8)
        dx -= (1 - e) * 720 * side
        if e < 1:
            dy -= 14 * abs(math.sin(two_pi * t * 2.6))
            angle += 2 * math.sin(two_pi * t * 2.6) * (1 - e)
    elif kind == "jump":   # surprised: a quick jump, then leaning back a little
        if t < 0.38:
            dy -= 70 * math.sin(math.pi * t / 0.38)
        angle += 3 * side * _ease(t / 0.2) * max(0.0, 1 - t / 1.4)
    elif kind == "tilt":
        angle += 3.2 * math.sin(two_pi * t / 4.5 + seed)
    elif kind == "slump":
        sy *= 0.975
        dy += 6
        angle += 1.2 * math.sin(two_pi * t / 5)
    return dx, dy, angle, sx, sy


class Stage:
    """Draws the frames of a reel: background, characters (placed by the line's camera shot and frame settings),
    name tag and captions. Used for the video and for single preview pictures, so both always match."""

    def __init__(self, reel: dict[str, Any], asset_dir: Optional[Path] = None):
        from PIL import Image  # noqa: F401  (checks Pillow is there)
        self.reel = clean_reel(reel)
        self.cast, self.scenes, self.look = self.reel["cast"], self.reel["scenes"], self.reel["look"]
        self.assets = Path(asset_dir) if asset_dir else Path(".")
        self.multi = len(self.cast) > 1
        self.sprites_src = {i: load_sprite(self.assets / c["image"]) for i, c in enumerate(self.cast) if c["kind"] == "ai"}
        self.expr_src: dict[tuple, Any] = {}
        self.big_src: dict[tuple, Any] = {}
        self.cache: dict[tuple, Any] = {}
        self.backgrounds: dict[str, Any] = {}
        self.name_font = _font(46, " ".join(c.get("name", "") for c in self.cast))

    def expression(self, ci: int, mood: str) -> Optional[dict[str, Any]]:
        """The picture for this mood, if the character has one that opens fine."""
        e = (self.cast[ci].get("expressions") or {}).get(mood)
        if not e or mood == "happy":
            return None
        if (ci, mood) not in self.expr_src:
            try:
                load_sprite(self.assets / e["image"])
                self.expr_src[(ci, mood)] = e
            except RenderError:
                self.expr_src[(ci, mood)] = None
        return self.expr_src[(ci, mood)]

    def source(self, ci: int, zoom: float, mood: str = ""):
        """An AI picture (the mood's own picture if there is one) at the right size; bigger shots load it bigger so it stays sharp."""
        zoom = round(zoom, 2)
        e = self.expression(ci, mood) if mood else None
        image = e["image"] if e else self.cast[ci]["image"]
        if zoom == 1.0 and not e:
            return self.sprites_src[ci]
        if (image, zoom) not in self.big_src:
            self.big_src[(image, zoom)] = load_sprite(self.assets / image, zoom)
        return self.big_src[(image, zoom)]

    def talk_src(self, ci: int, zoom: float):
        """The character's own "mouth open" picture, if it has one that opens fine."""
        talk = self.cast[ci].get("talk")
        if not talk:
            return None
        key = (talk, round(zoom, 2))
        if key not in self.big_src:
            try:
                self.big_src[key] = load_sprite(self.assets / talk, zoom)
            except RenderError:
                self.big_src[key] = None
        return self.big_src[key]

    def sprite(self, ci: int, mood: str, loud: float, blink: bool, look_dir: int, small: bool, zoom: float = 1.0):
        from PIL import Image
        zoom = round(zoom, 2)
        q = round(loud * 4) / 4
        e = self.expression(ci, mood) if ci in self.sprites_src else None
        face = (e["face"] if e else self.cast[ci].get("face")) if ci in self.sprites_src else None
        emood = mood if e else ""
        level = 0 if loud < 0.1 else 1 if loud < 0.32 else 2 if loud < 0.6 else 3
        if ci not in self.sprites_src:
            key = (ci, mood, q, blink, look_dir, small, zoom)
        elif face:
            key = (ci, emood, level, blink, small, zoom)
        else:
            key = (ci, emood, q, small, zoom)
        if key not in self.cache:
            if len(self.cache) > 400:
                self.cache.clear()
            talk = self.talk_src(ci, zoom) if ci in self.sprites_src and face and not e else None
            if talk is not None:
                # its own painted open mouth: open on louder sounds, closed in between (and it still blinks)
                img = face_frame(talk if level >= 2 else self.source(ci, zoom), face, 0, blink)
            elif ci in self.sprites_src and face:
                img = face_frame(self.source(ci, zoom, emood), face, level, blink)   # the mouth moves with the voice
            elif ci in self.sprites_src:
                src = self.source(ci, zoom, emood)
                sx, sy = 1 - 0.012 * q, 1 + 0.02 * q      # no face found: a small stretch while talking
                img = src.resize((max(1, int(src.width * sx)), max(1, int(src.height * sy))), Image.BILINEAR)
            else:
                img = draw_character(self.cast[ci], mood, q, blink, look_dir)
                if zoom != 1.0:
                    img = img.resize((max(1, int(img.width * zoom)), max(1, int(img.height * zoom))), Image.LANCZOS)
            if small:
                img = img.resize((int(img.width * 0.86), int(img.height * 0.86)), Image.BILINEAR)
            self.cache[key] = img
        return self.cache[key]

    def background(self, si: int, f: int, frames: int):
        sc = self.scenes[si]
        pic = sc["bg_image"] if self.look["background"] == "ai" and sc["bg_image"] else ""
        if not pic:
            key = ("colour", sc["bg"], si)
            if key not in self.backgrounds:
                self.backgrounds[key] = colour_background(sc["bg"], si * 7 + 3)
            return self.backgrounds[key].copy()
        if pic not in self.backgrounds:
            self.backgrounds[pic] = picture_background(self.assets / pic)
        big = self.backgrounds[pic]
        dx, dy = big.width - W, big.height - H
        p = (si % 2 + (f / max(1, frames - 1)) * (1 if si % 2 == 0 else -1))   # slow pan across the painted scene
        p = min(1.0, max(0.0, p))
        return big.crop((int(dx * p), int(dy * (1 - p) * 0.6), int(dx * p) + W, int(dy * (1 - p) * 0.6) + H))

    def frame(self, si: int, f: int, frames: int, loud_at: Callable[[int], float], clock: int, active_word: int, caps: dict,
              blinks: bool = True):
        """One finished frame of line `si`. `loud_at(ci)` is how loud character ci is speaking right now."""
        from PIL import Image, ImageDraw
        sc, cast, multi = self.scenes[si], self.cast, self.multi
        frame = self.background(si, f, frames)
        speaker = sc["speaker"]
        shot = sc.get("shot", "both")
        if speaker == NARRATOR or (shot == "solo" and not multi):
            shot = "both"
        fr = sc.get("frame") or {}
        size, mx, my = fr.get("size", 1.0), fr.get("x", 0), fr.get("y", 0)
        if shot == "both":   # x = how far apart the two are
            slots = [(0, W // 2)] if not multi else [(0, 30 + CHAR_W // 2 - mx), (1, W - 30 - CHAR_W // 2 + mx)]
        else:                # one character on screen: the speaker, x moves it sideways
            slots = [(speaker, W // 2 + mx)]
        zoom = {"both": 1.0, "solo": 1.15, "close": 2.7}[shot] * size
        tops, centres = {}, {}
        for ci, cx in slots:
            talking = ci == speaker or (not multi and speaker != NARRATOR)
            loud = loud_at(ci) if talking else 0.0
            blink = blinks and ((f + ci * 37 + si * 11) % 70) < 3
            mood = sc["mood"] if talking else "happy"
            look_dir = (1 if ci == 0 else -1) if multi and shot == "both" else 0
            small = multi and not talking and shot == "both"
            img = self.sprite(ci, mood, loud, blink, look_dir, small, zoom)
            side = 1 if (cx < W // 2 or (cx == W // 2 and ci == 0)) else -1
            mdx, mdy, angle, msx, msy = motion(sc.get("move", "auto"), sc["mood"], f / FPS, loud, talking, side, ci * 1.7 + si * 0.9)
            if shot == "close":   # big on screen: smaller moves
                mdx, mdy, angle = mdx * 0.5, mdy * 0.5, angle * 0.35
            if msx != 1.0 or msy != 1.0:
                img = img.resize((max(1, int(img.width * msx)), max(1, int(img.height * msy))), Image.BILINEAR)
            if shot == "close":   # head and shoulders fill the screen under the captions
                feet = (cx + mdx, 540 + my + img.height + mdy)
            else:                 # standing on the floor; y moves them down (and out of the picture)
                feet = (cx + mdx, H - 250 + my + mdy)
            h = img.height
            if abs(angle) >= 0.15:   # turn around the feet
                a = round(angle * 4) / 4
                img = img.rotate(a, resample=Image.BILINEAR, expand=True)
                r = math.radians(a)
                bx = int(feet[0] - img.width / 2 - h / 2 * math.sin(r))
                by = int(feet[1] - img.height / 2 - h / 2 * math.cos(r))
            else:
                bx, by = int(feet[0] - img.width / 2), int(feet[1] - h)
            frame.paste(img, (bx, by), img)
            tops[ci] = by + (img.getbbox() or (0, 0))[1]
            centres[ci] = int(cx + mdx)
        if speaker != NARRATOR and shot != "close" and speaker in tops and tops[speaker] > 330:
            d = ImageDraw.Draw(frame)
            d.text((centres[speaker], tops[speaker] - 34), cast[speaker]["name"], font=self.name_font, anchor="mm",
                   fill=(255, 255, 255), stroke_width=7, stroke_fill=(20, 20, 30))
        if self.look["captions"] != "none":
            key = active_word if self.look["captions"] == "big" else 0
            if key not in caps:
                caps[key] = caption_layer(sc["line"], active_word, self.look["captions"], title=si == 0)
            cap = caps[key]
            slide = max(0, 60 - f * 15) if f < 4 else 0
            frame.paste(cap, (0, 210 + slide), cap)
        return frame


def still(reel: dict[str, Any], index: int, out: Path, asset_dir: Optional[Path] = None) -> Path:
    """A preview picture of line `index` (mid-sentence, mouth open), drawn exactly like the video."""
    st = Stage(reel, asset_dir)
    if not 0 <= index < len(st.scenes):
        raise RenderError("No such line")
    img = st.frame(index, 12, 24, lambda ci: 0.45, 0, 1, {}, blinks=False)
    img.convert("RGB").resize((W // 2, H // 2)).save(out, quality=86)
    return out


def render(reel: dict[str, Any], out_mp4: Path, ffmpeg: str, poster: Optional[Path] = None,
           progress: Optional[Callable[[float], None]] = None, cancelled: Callable[[], bool] = lambda: False,
           voice_fn: Optional[VoiceFn] = None, asset_dir: Optional[Path] = None) -> float:
    """Render the reel to `out_mp4`. Returns its length in seconds. Pictures (character images, backgrounds)
    are paths relative to `asset_dir`."""
    from PIL import ImageDraw
    st = Stage(reel, asset_dir)
    cast, scenes = st.cast, st.scenes
    voice_fn = voice_fn or default_voice_fn
    with tempfile.TemporaryDirectory(prefix="den-reel-") as tmp:
        tmpd = Path(tmp)
        # 1. voice for every line; scene length follows the voice
        audio = array.array("h")
        timeline = []
        for i, sc in enumerate(scenes):
            if cancelled():
                raise RenderError("Stopped")
            char = cast[0] if sc["speaker"] == NARRATOR else cast[sc["speaker"]]
            raw = voice_fn(sc["line"], char, tmpd / f"raw{i}", st.look["speed"])
            wav = to_clean_wav(raw, tmpd / f"l{i}.wav", ffmpeg) if raw and Path(raw).exists() else None
            samples = squeeze_silence(read_wav(wav)) if wav else array.array("h")
            if not samples:
                samples = array.array("h", bytes(2 * int(RATE * max(2.0, len(sc["line"].split()) * 0.38))))
            samples.extend(array.array("h", bytes(2 * int(RATE * GAP))))
            frames = max(FPS, math.ceil(len(samples) / RATE * FPS))
            timeline.append({"frames": frames, "loud": loudness(samples), "talk": len(samples) - int(RATE * GAP)})
            audio.extend(samples)
            if progress:
                progress(0.2 * (i + 1) / len(scenes))
        total_frames = sum(t["frames"] for t in timeline)
        audio.extend(array.array("h", bytes(2 * max(0, int(total_frames / FPS * RATE) - len(audio) + RATE))))
        if sys.byteorder == "big":
            audio.byteswap()
        wav_path = tmpd / "voice.wav"
        with wave.open(str(wav_path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(audio.tobytes())

        # 2. frames, piped straight into FFmpeg
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
               "-i", "-", "-i", str(wav_path), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", "-movflags", "+faststart", str(out_mp4)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        done = 0
        try:
            for si, (sc, t) in enumerate(zip(scenes, timeline)):
                words = sc["line"].split()
                caps: dict[int, Any] = {}
                talk_frames = max(1, t["talk"] / RATE * FPS)
                for f in range(t["frames"]):
                    if cancelled():
                        raise RenderError("Stopped")
                    active = min(len(words) - 1, int(f / talk_frames * len(words))) if f < talk_frames else -1
                    loud_now = t["loud"][f] if f < len(t["loud"]) else 0.0
                    frame = st.frame(si, f, t["frames"], lambda ci: loud_now, done + f, active, caps)
                    d = ImageDraw.Draw(frame)
                    d.rectangle([0, H - 16, int(W * (done + f + 1) / total_frames), H], fill=(255, 214, 64))
                    proc.stdin.write(frame.tobytes())
                    if poster and si == 0 and f == min(t["frames"] - 1, FPS):
                        frame.resize((360, 640)).save(poster, quality=82)
                done += t["frames"]
                if progress:
                    progress(0.2 + 0.8 * done / total_frames)
            proc.stdin.close()
            err = proc.stderr.read().decode("utf-8", "replace")
            if proc.wait(timeout=300) != 0:
                raise RenderError(f"FFmpeg failed: {err[-300:]}")
        except BrokenPipeError:
            err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
            raise RenderError(f"FFmpeg stopped early: {err[-300:]}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.stderr:
                proc.stderr.close()
            if proc.returncode not in (0, None) or cancelled():
                out_mp4.unlink(missing_ok=True)
        return total_frames / FPS


def preview_png(char: dict[str, Any], out: Path) -> Path:
    """A still of a drawn character (for the Characters page)."""
    draw_character(clean_char(char), "happy", 0.0, False, 0).save(out)
    return out


if __name__ == "__main__":   # quick manual check: python render.py out.mp4
    demo = {"cast": [{"name": "Mia", "color": "#FF8FB1", "species": "cat", "accessory": "bow"},
                     {"name": "Leo", "color": "#6FD3FF", "species": "robot"}],
            "look": {"captions": "big"},
            "scenes": [{"speaker": 0, "line": "Did you know most people save money the wrong way?", "mood": "surprised", "bg": "#5B6CFF"},
                       {"speaker": 1, "line": "Wait, what? I put money aside at the end of the month!", "mood": "thinking", "bg": "#22B58A"},
                       {"speaker": 0, "line": "That's the problem. Pay yourself first, on payday.", "mood": "excited", "bg": "#FF7B5C"}]}
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "demo.mp4")
    print(render(demo, out, find_ffmpeg() or "ffmpeg", out.with_suffix(".jpg"), lambda p: print(f"{p:.0%}", end=" ", flush=True)))
