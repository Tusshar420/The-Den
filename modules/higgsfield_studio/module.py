"""
Higgsfield videos (a tab inside Reel Studio).

The owner pastes a Higgsfield API key (id + secret) once. Then: describe a video (or give a picture link),
pick length and shape, press Make. The module sends it to Higgsfield, waits for it, downloads the MP4 into
static/reels/higgsfield/ and lists it. Only the video description and settings leave this computer.

Commands (JSON string in, dict out, never raises): higgs-status, higgs-settings, higgs-make, higgs-delete.
A module, so a change needs POST /modules/higgsfield_studio/reload, never a restart.
"""

from __future__ import annotations

import json
import re
import secrets as pysecrets
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

API = "https://api.higgsfield.ai"
VIDEO_DIR = Path(__file__).resolve().parents[2] / "static" / "reels" / "higgsfield"
VIDEO_URL = "/static/reels/higgsfield/"
POLL_SECONDS = 6
# label, text-to-video path, picture-to-video path
MODELS = {
    "kling-std": ("Kling 3.0 · standard (cheaper)", "kling-video/v3.0/std/text-to-video", "kling-video/v3.0/std/image-to-video"),
    "kling-pro": ("Kling 3.0 · pro (best quality)", "kling-video/v3.0/pro/text-to-video", "kling-video/v3.0/pro/image-to-video"),
}
SHAPES = {"9:16": "Tall (Reels, Shorts)", "16:9": "Wide (YouTube)", "1:1": "Square"}
BUSY = ("sending", "making")


class HiggsError(Exception):
    """A problem with a plain-words message for the owner."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _http(method: str, url: str, headers: dict[str, str], body: Optional[dict] = None, timeout: int = 60) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            d = json.loads(e.read() or b"{}").get("detail", "")
            detail = d if isinstance(d, str) else json.dumps(d)[:300]
        except Exception:
            pass
        raise HiggsError(explain_http(e.code, detail), ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise HiggsError(f"Couldn't reach Higgsfield ({getattr(e, 'reason', e)}). Check the internet and try again") from None
    try:
        return json.loads(raw or b"{}")
    except ValueError:
        raise HiggsError("Higgsfield sent back something unreadable") from None


def explain_http(code: int, detail: str = "") -> str:
    plain = {
        401: "Higgsfield didn't accept the key. Check the key ID and secret in Higgsfield settings",
        403: "Your Higgsfield account is out of credits. Add credits on higgsfield.ai, then try again",
        404: "Higgsfield doesn't know this video model on your account",
        422: "Higgsfield didn't like these settings" + (f" ({detail})" if detail else ""),
        423: "This Higgsfield model is paused for now. Try again later or pick the other model",
        429: "Higgsfield is busy with too many of your videos. Wait a bit and try again",
        503: "This Higgsfield model isn't available right now. Try again later",
    }
    if code in plain:
        return plain[code]
    return f"Higgsfield had a problem (error {code})" + (f": {detail}" if detail else "")


def clean_video(data: dict[str, Any]) -> dict[str, Any]:
    """Check what the page sent; return clean values or raise HiggsError."""
    prompt = str(data.get("prompt") or "").strip()
    image = str(data.get("image_url") or "").strip()
    if not prompt and not image:
        raise HiggsError("Describe the video you want first")
    if image and not re.match(r"^https?://\S+$", image):
        raise HiggsError("The picture link must start with https:// (a public link to the picture)")
    model = data.get("model") if data.get("model") in MODELS else "kling-std"
    shape = data.get("shape") if data.get("shape") in SHAPES else "9:16"
    try:
        seconds = max(3, min(15, int(data.get("seconds") or 5)))
    except (TypeError, ValueError):
        raise HiggsError("How long? Give a number of seconds from 3 to 15") from None
    return {"prompt": prompt[:2500], "image_url": image, "model": model, "shape": shape, "seconds": seconds,
            "sound": "off" if data.get("sound") is False or data.get("sound") == "off" else "on"}


def request_body(v: dict[str, Any], with_shape: bool = True) -> dict[str, Any]:
    body: dict[str, Any] = {"duration": v["seconds"], "sound": v["sound"]}
    if v.get("prompt"):
        body["prompt"] = v["prompt"]
    if v.get("image_url"):
        body["image_url"] = v["image_url"]
    elif with_shape:
        body["aspect_ratio"] = v["shape"]   # a picture sets its own shape
    return body


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        for name, fn, desc in (
            ("higgs-status", self.status, "Higgsfield: everything the page shows"),
            ("higgs-settings", self.save_settings, "Higgsfield: save or remove the API key"),
            ("higgs-make", self.make, "Higgsfield: make a video from a description"),
            ("higgs-delete", self.delete, "Higgsfield: delete a video"),
        ):
            ctx.register_command(name, self._command(fn), desc)

    def start(self):
        # a video that was being made when the Den stopped: keep waiting for it
        for v in self._videos():
            if v.get("status") in BUSY and v.get("request_id"):
                self._spawn(v["id"], resume=True)

    def stop(self):
        self._stop.set()
        for t in self._threads:
            t.join(timeout=10)

    # ----------------------------------------------------------------- plumbing

    def _command(self, fn: Callable[[dict], dict]):
        def run(arg: str):
            try:
                data = json.loads(arg or "{}")
                data = data if isinstance(data, dict) else {}
            except ValueError:
                data = {}
            try:
                return fn(data)
            except HiggsError as e:
                return {"error": str(e)}
            except Exception as e:
                self.ctx.log.exception("Higgsfield command failed")
                return {"error": f"Something went wrong: {e}"}
        return run

    def _settings(self) -> dict[str, str]:
        s = self.ctx.get_state("settings") or {}
        return {"key_id": s.get("key_id") or self.ctx.secret("HIGGSFIELD_KEY_ID") or "",
                "key_secret": s.get("key_secret") or self.ctx.secret("HIGGSFIELD_KEY_SECRET") or ""}

    def _auth(self) -> dict[str, str]:
        s = self._settings()
        if not s["key_id"]:
            raise HiggsError("Add your Higgsfield key first (press Connect Higgsfield on this page)")
        # one combined key is sent as it is; an older two-part key is joined with a colon
        return {"Authorization": f"Key {s['key_id']}" + (f":{s['key_secret']}" if s["key_secret"] else "")}

    def _videos(self) -> list[dict[str, Any]]:
        return list(self.ctx.get_state("videos") or [])

    def _update(self, vid: str, **changes: Any) -> Optional[dict[str, Any]]:
        with self._lock:
            items = self._videos()
            for it in items:
                if it["id"] == vid:
                    it.update(changes)
                    self.ctx.set_state("videos", items)
                    return it
        return None

    def _get(self, vid: Any) -> Optional[dict[str, Any]]:
        return next((x for x in self._videos() if x["id"] == str(vid)), None)

    # ----------------------------------------------------------------- commands

    def status(self, data: dict[str, Any]) -> dict[str, Any]:
        s = self._settings()
        return {
            "ready": bool(s["key_id"]),
            "key_hint": ("…" + s["key_id"][-4:]) if len(s["key_id"]) > 8 else ("saved" if s["key_id"] else ""),
            "models": [{"id": k, "label": m[0]} for k, m in MODELS.items()],
            "shapes": [{"id": k, "label": l} for k, l in SHAPES.items()],
            "videos": [{**v, "video_url": VIDEO_URL + v["file"] if v.get("file") else ""} for v in self._videos()],
        }

    def save_settings(self, data: dict[str, Any]) -> dict[str, Any]:
        if data.get("clear"):
            self.ctx.set_state("settings", {})
            return self.status({})
        kid, sec = str(data.get("key_id") or "").strip(), str(data.get("key_secret") or "").strip()
        if not kid:
            raise HiggsError("Paste your Higgsfield API key")
        if re.search(r"\s", kid + sec):
            raise HiggsError("The key has a space or line break in it. Paste it again")
        self.ctx.set_state("settings", {"key_id": kid, "key_secret": sec})
        return self.status({})

    def make(self, data: dict[str, Any]) -> dict[str, Any]:
        v = clean_video(data)
        self._auth()
        if sum(1 for x in self._videos() if x.get("status") in BUSY) >= 3:
            raise HiggsError("Three videos are already being made. Wait for one to finish")
        item = {"id": pysecrets.token_hex(5), **v, "status": "sending", "request_id": "", "file": "", "error": "",
                "created": _now(), "note": "Sending to Higgsfield…"}
        with self._lock:
            items = self._videos() + [item]
            keep = max(5, int(self.ctx.config.get("max_videos_kept", 60)))
            for old in [x for x in items if x.get("status") not in BUSY][:-keep]:
                self._remove_file(old)
                items.remove(old)
            self.ctx.set_state("videos", items)
        self._spawn(item["id"])
        return self.status({})

    def delete(self, data: dict[str, Any]) -> dict[str, Any]:
        v = self._get(data.get("id"))
        if not v:
            raise HiggsError("That video isn't there any more")
        if v.get("status") in BUSY:
            raise HiggsError("Wait until it finishes (or fails), then delete it")
        self._remove_file(v)
        with self._lock:
            self.ctx.set_state("videos", [x for x in self._videos() if x["id"] != v["id"]])
        return self.status({})

    def _remove_file(self, v: dict[str, Any]) -> None:
        if v.get("file"):
            try:
                (VIDEO_DIR / Path(v["file"]).name).unlink(missing_ok=True)
            except OSError:
                pass

    # ----------------------------------------------------------------- the work

    def _spawn(self, vid: str, resume: bool = False) -> None:
        t = threading.Thread(target=self._work, args=(vid, resume), daemon=True, name="den-higgsfield")
        self._threads = [x for x in self._threads if x.is_alive()] + [t]
        t.start()

    def _work(self, vid: str, resume: bool) -> None:
        try:
            v = self._get(vid)
            if not v:
                return
            headers = self._auth()
            if not resume:
                self._submit(v, headers)
                v = self._get(vid) or v
            url = self._wait(v, headers)
            self._download(v, url)
        except HiggsError as e:
            self._update(vid, status="failed", error=str(e), note="")
        except Exception as e:
            self.ctx.log.exception("Higgsfield video failed")
            self._update(vid, status="failed", error=f"Something went wrong: {e}", note="")

    def _submit(self, v: dict[str, Any], headers: dict[str, str]) -> None:
        path = MODELS[v["model"]][2 if v.get("image_url") else 1]
        hdrs = {**headers, "Idempotency-Key": v["id"] + pysecrets.token_hex(4)}
        try:
            r = _http("POST", f"{API}/{path}", hdrs, request_body(v))
        except HiggsError as e:
            if "didn't like these settings" not in str(e) or v.get("image_url"):
                raise
            # some models don't take a shape: try once more without it
            hdrs["Idempotency-Key"] = v["id"] + pysecrets.token_hex(4)
            r = _http("POST", f"{API}/{path}", hdrs, request_body(v, with_shape=False))
        rid = r.get("request_id")
        if not rid:
            raise HiggsError("Higgsfield didn't accept the video (no request number came back)")
        self._update(v["id"], request_id=rid, status="making", note="Higgsfield is making your video…")

    def _wait(self, v: dict[str, Any], headers: dict[str, str]) -> str:
        deadline = time.time() + max(5, int(self.ctx.config.get("wait_minutes", 25))) * 60
        misses = 0
        while time.time() < deadline:
            if self._stop.wait(POLL_SECONDS):
                raise HiggsError("The Den was stopped while the video was being made. It will carry on at next start")
            try:
                r = _http("GET", f"{API}/requests/{v['request_id']}/status", headers)
                misses = 0
            except HiggsError:
                misses += 1
                if misses >= 5:
                    raise
                continue
            st = r.get("status")
            if st == "completed":
                url = (r.get("video") or {}).get("url") or ""
                if not url:
                    raise HiggsError("Higgsfield finished but sent no video")
                return url
            if st == "failed":
                raise HiggsError("Higgsfield couldn't make this video" + (f": {r['error']}" if r.get("error") else ""))
            if st == "nsfw":
                raise HiggsError("Higgsfield blocked this video because of its content rules. Change the description")
            if st == "canceled":
                raise HiggsError("The video was canceled")
            self._update(v["id"], note="Waiting in line…" if st == "queued" else "Higgsfield is making your video…")
        raise HiggsError("Higgsfield is taking too long. Your credits may still be used; check higgsfield.ai")

    def _download(self, v: dict[str, Any], url: str) -> None:
        self._update(v["id"], note="Saving the video…")
        VIDEO_DIR.mkdir(parents=True, exist_ok=True)
        name = f"{v['id']}.mp4"
        tmp = VIDEO_DIR / (name + ".part")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "the-den"}), timeout=120) as r, open(tmp, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.replace(VIDEO_DIR / name)
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            tmp.unlink(missing_ok=True)
            raise HiggsError(f"The video was made but couldn't be saved ({e}). Try again") from None
        self._update(v["id"], status="ready", file=name, note="", finished=_now())
