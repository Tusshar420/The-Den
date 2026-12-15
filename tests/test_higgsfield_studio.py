"""modules/higgsfield_studio: checks the owner's input, sends the right request to Higgsfield,
waits, downloads the video, and explains errors in plain words. Higgsfield itself is faked."""

import importlib.util
import logging
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ROOT

_spec = importlib.util.spec_from_file_location("higgsfield_module", ROOT / "modules/higgsfield_studio/module.py")
hf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hf)


class FakeCtx:
    def __init__(self):
        self.config, self.state, self.commands = {"max_videos_kept": 60, "wait_minutes": 1}, {}, {}
        self.log = logging.getLogger("test.higgsfield")

    def get_state(self, k, default=None):
        return self.state.get(k, default)

    def set_state(self, k, v):
        self.state[k] = v

    def secret(self, name):
        return ""

    def register_command(self, name, fn, desc):
        self.commands[name] = fn


class Higgsfield(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.object(hf, "VIDEO_DIR", Path(self.tmp.name))
        p.start()
        self.addCleanup(p.stop)
        self.ctx = FakeCtx()
        self.mod = hf.Module()
        self.mod.initialize(self.ctx)
        self.addCleanup(self.mod.stop)

    def test_needs_description_and_key(self):
        self.assertIn("Describe", self.mod._command(self.mod.make)('{}')["error"])
        self.assertIn("key", self.mod._command(self.mod.make)('{"prompt":"a cat"}')["error"])

    def test_clean_video_limits(self):
        v = hf.clean_video({"prompt": "x", "seconds": 99, "shape": "bad", "model": "bad", "sound": False})
        self.assertEqual((v["seconds"], v["shape"], v["model"], v["sound"]), (15, "9:16", "kling-std", "off"))
        with self.assertRaises(hf.HiggsError):
            hf.clean_video({"prompt": "x", "image_url": "file:///etc/passwd"})

    def test_key_is_never_sent_back_to_the_page(self):
        self.ctx.commands["higgs-settings"]('{"key_id":"abcd1234efgh","key_secret":"SECRETVALUE"}')
        st = self.ctx.commands["higgs-status"]("{}")
        self.assertTrue(st["ready"])
        self.assertNotIn("SECRETVALUE", str(st))
        self.assertNotIn("abcd1234efgh", str(st))

    def test_full_run_downloads_the_video(self):
        self.ctx.commands["higgs-settings"]('{"key_id":"id","key_secret":"sec"}')
        calls = []

        def fake_http(method, url, headers, body=None, timeout=60):
            calls.append((method, url, headers, body))
            if method == "POST":
                return {"request_id": "r1", "status": "queued"}
            return {"status": "completed", "video": {"url": "https://example.com/v.mp4"}}

        class Resp:
            def __init__(self): self.b = [b"mp4data", b""]
            def read(self, n=-1): return self.b.pop(0)
            def __enter__(self): return self
            def __exit__(self, *a): return False

        with mock.patch.object(hf, "_http", fake_http), mock.patch.object(hf, "POLL_SECONDS", 0), \
             mock.patch.object(hf.urllib.request, "urlopen", lambda *a, **k: Resp()):
            out = self.ctx.commands["higgs-make"]('{"prompt":"a cat on a roof","seconds":8}')
            self.assertNotIn("error", out)
            for t in list(self.mod._threads):
                t.join(10)
        v = self.mod._videos()[0]
        self.assertEqual(v["status"], "ready", v)
        self.assertTrue((Path(self.tmp.name) / v["file"]).read_bytes() == b"mp4data")
        post = calls[0]
        self.assertTrue(post[1].endswith("kling-video/v3.0/std/text-to-video"))
        self.assertEqual(post[2]["Authorization"], "Key id:sec")
        self.assertEqual(post[3]["duration"], 8)
        self.assertEqual(post[3]["aspect_ratio"], "9:16")

    def test_single_key_is_sent_as_it_is(self):
        self.ctx.commands["higgs-settings"]('{"key_id":"onlyonekey123"}')
        self.assertTrue(self.ctx.commands["higgs-status"]("{}")["ready"])
        self.assertEqual(self.mod._auth()["Authorization"], "Key onlyonekey123")

    def test_failure_is_plain(self):
        self.ctx.commands["higgs-settings"]('{"key_id":"id","key_secret":"sec"}')
        with mock.patch.object(hf, "_http", side_effect=hf.HiggsError(hf.explain_http(403))):
            self.ctx.commands["higgs-make"]('{"prompt":"x"}')
            for t in list(self.mod._threads):
                t.join(10)
        v = self.mod._videos()[0]
        self.assertEqual(v["status"], "failed")
        self.assertIn("credits", v["error"])


if __name__ == "__main__":
    unittest.main()
