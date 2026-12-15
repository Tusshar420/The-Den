"""Reel Studio (modules/reel_studio): script cleaning, research parsing and a real short render."""

import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "modules" / "reel_studio"


def _load():
    pkg = types.ModuleType("reel_studio_t")
    pkg.__path__ = [str(ROOT)]
    sys.modules["reel_studio_t"] = pkg
    mods = {}
    for name in ("render", "module"):
        spec = importlib.util.spec_from_file_location(f"reel_studio_t.{name}", ROOT / f"{name}.py")
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        mods[name] = m
    return mods["render"], mods["module"]


render, module = _load()


class CleanTests(unittest.TestCase):
    def test_clean_reel_fixes_bad_input(self):
        r = render.clean_reel({"characters": [{"name": "A", "color": "nope"}, {"name": "B", "color": "#112233"}, {"name": "C"}],
                               "scenes": [{"speaker": 7, "line": "Hi 👀  there", "mood": "weird", "bg": "zz"},
                                          {"speaker": "narrator", "line": "Wow"}, {"line": ""}, "bad"]})
        self.assertEqual(len(r["cast"]), 2)
        self.assertEqual(r["cast"][1]["color"], "#112233")
        self.assertEqual([s["line"] for s in r["scenes"]], ["Hi there", "Wow"])
        self.assertEqual(r["scenes"][0]["speaker"], 1)
        self.assertEqual(r["scenes"][0]["mood"], "happy")
        self.assertEqual(r["scenes"][1]["speaker"], "narrator")

    def test_strategy_numbers(self):
        posts = [{"url": u, "video": True, "views": v, "likes": v // 20, "comments": v // 500, "posted": "2026-12-01",
                  "seconds": sec} for u, v, sec in (("a", 1000, 20), ("b", 2000, 25), ("c", 3000, 30), ("d", 12000, 18))]
        posts.append({"url": "e", "video": False, "views": 0, "likes": 5, "comments": 0, "posted": "", "seconds": 0})
        rows = module.score_posts(posts, "#x", today="2026-12-11")
        self.assertEqual(len(rows), 4)
        d = next(r for r in rows if r["url"] == "d")
        self.assertEqual(d["outlier"], 4.0)          # 12000 / typical 3000
        self.assertEqual(d["per_day"], 1200)         # posted 10 days ago
        self.assertAlmostEqual(d["er"], 5.2, places=1)
        b = module.benchmarks_of(rows)
        self.assertEqual(b["typical_views"], 3000)
        self.assertEqual(b["winners"], 1)
        self.assertEqual(b["winner_seconds"], 18)
        self.assertEqual(module.usernames_of("@One, https://www.instagram.com/two_2/?x=1 bad!name"), ["one", "two_2"])

    def test_merge_talk_lines_up_the_mouth(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)

            def char(shift, open_mouth):
                im = Image.new("RGBA", (400, 600), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                x, y = shift
                d.ellipse((100 + x, 100 + y, 300 + x, 300 + y), fill=(150, 160, 170, 255))      # head
                d.ellipse((150 + x, 160 + y, 175 + x, 185 + y), fill=(20, 20, 20, 255))         # eyes
                d.ellipse((225 + x, 160 + y, 250 + x, 185 + y), fill=(20, 20, 20, 255))
                d.rectangle((160 + x, 300 + y, 240 + x, 560 + y), fill=(90, 120, 200, 255))     # body
                if open_mouth:
                    d.ellipse((175 + x, 225 + y, 225 + x, 265 + y), fill=(120, 20, 30, 255))
                else:
                    d.line((175 + x, 240 + y, 225 + x, 240 + y), fill=(40, 20, 20, 255), width=4)
                return im
            char((0, 0), False).save(tmp / "base.png")
            char((6, -4), True).save(tmp / "talk.png")      # the AI repaint moved it a little
            face = {"mouth": [0.375, 0.27, 0.625, 0.34], "eyes": []}   # fractions of the trimmed picture
            self.assertTrue(render.merge_talk(tmp / "base.png", tmp / "talk.png", face, tmp / "out.png"))
            out = Image.open(tmp / "out.png").convert("RGBA")
            self.assertEqual(out.getpixel((200, 245))[:3], (120, 20, 30))          # open mouth, in the original's place
            self.assertEqual(out.getpixel((162, 172)), (20, 20, 20, 255))          # eyes untouched
            self.assertEqual(out.getpixel((200, 450)), (90, 120, 200, 255))        # body untouched
            self.assertEqual(out.getchannel("A").getbbox(), Image.open(tmp / "base.png").getchannel("A").getbbox())

    def test_clean_strategy(self):
        st = module.clean_strategy({"summary": "S", "pillars": [{"name": "Tips", "share": "60"}, "junk"],
                                    "calendar": [{"idea": "I1", "pillar": "Tips", "hook": "H"}, {"pillar": "no idea"}],
                                    "hashtag_sets": {"broad": ["#AI", "bad tag!"]}, "hook_patterns": [{"pattern": "P", "ours": "O"}]})
        self.assertEqual(st["pillars"][0]["share"], 60)
        self.assertEqual([c["day"] for c in st["calendar"]], [1])
        self.assertEqual(st["hashtag_sets"]["broad"], ["ai"])
        self.assertEqual(st["hooks"], ["P e.g. O"])

    def test_clean_reel_needs_lines(self):
        with self.assertRaises(render.RenderError):
            render.clean_reel({"scenes": [{"line": " "}]})

    def test_research_sorted_and_deduped(self):
        items = [{"url": "a", "videoPlayCount": 10, "caption": "x"}, {"url": "b", "videoViewCount": 500},
                 {"url": "a", "videoPlayCount": 99}, {"url": "", "videoPlayCount": 1000}, {"url": "c", "type": "Image"}]
        out = module.clean_research(items)
        self.assertEqual([r["url"] for r in out], ["b", "a"])

    def test_hashtags_and_json(self):
        self.assertEqual(module.hashtags_of("#Money, tips  bad-tag ok_2"), ["money", "tips", "ok_2"])
        self.assertEqual(module.parse_json('Sure!\n```json\n{"a": 1}\n```'), {"a": 1})
        with self.assertRaises(module.ReelError):
            module.parse_json("no json here")

    def test_clean_look_and_drawn_preview(self):
        look = module.clean_look({"background": "ai", "captions": "weird", "speed": 3})
        self.assertEqual((look["background"], look["captions"], look["speed"]), ("ai", "big", 1.25))
        for sp in render.SPECIES:
            img = render.draw_character({"species": sp, "accessory": "hat", "color": "#123456"}, "sad", 0.5, True, 1)
            self.assertEqual(img.size, (render.CHAR_W, render.CHAR_H))

    def test_face_talks_and_blinks(self):
        from PIL import Image, ImageDraw
        self.assertIsNone(render.clean_face({"mouth": None}))
        self.assertIsNone(render.clean_face({"mouth": [0.9, 0.1, 0.2, 0.3]}))   # left after right
        face = render.clean_face({"mouth": [0.4, 0.3, 0.6, 0.34], "eyes": [[0.3, 0.2, 0.4, 0.25], "bad"], "skin": "#F0C090"})
        self.assertEqual(len(face["eyes"]), 1)
        img = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
        ImageDraw.Draw(img).ellipse([20, 20, 180, 180], fill=(240, 192, 144, 255))
        self.assertIs(render.face_frame(img, face, 0, False), img)
        open_ = render.face_frame(img, face, 3, True)
        self.assertEqual(open_.size, img.size)
        self.assertNotEqual(open_.getpixel((100, 128)), img.getpixel((100, 128)))   # the mouth is drawn open


@unittest.skipUnless(render.find_ffmpeg(), "no FFmpeg")
class SoundboxVoiceTests(unittest.TestCase):
    def test_only_english_and_hindi_voices_with_plain_labels(self):
        got = module.soundbox_voice_list(["af_heart", "bm_george", "hm_omega", "jf_alpha", "zf_xiaobei", "bad", "em_alex"])
        self.assertEqual([v["id"] for v in got], ["hm_omega", "af_heart", "bm_george"])
        self.assertEqual(got[0], {"id": "hm_omega", "label": "Omega · Hindi male", "gender": "male"})
        self.assertEqual(got[1]["label"], "Heart · American female")


class RenderTests(unittest.TestCase):
    def test_renders_a_short_reel(self):
        try:
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("no Pillow")
        reel = {"characters": [{"name": "Mia", "color": "#FF8FB1"}],
                "scenes": [{"speaker": 0, "line": "Hello there.", "mood": "excited", "bg": "#5B6CFF"}]}
        with tempfile.TemporaryDirectory() as d:
            out, poster = Path(d) / "r.mp4", Path(d) / "r.jpg"
            secs = render.render(reel, out, render.find_ffmpeg(), poster)
            self.assertGreater(secs, 0.5)
            self.assertGreater(out.stat().st_size, 10_000)
            self.assertTrue(poster.exists())


if __name__ == "__main__":
    unittest.main()
