"""Turn attached documents into plain text before Claude sees them (saves tokens).

When a file is attached (POST /uploads -> uploads.save) a PDF / Word / Excel / PowerPoint file is
converted with Microsoft's MarkItDown and the result is stored next to it as <id>.md. From then on
the text is what Claude is pointed at (prompt_for_agent) and what API models get (inline_text).
Pictures and plain text files are left alone. If a conversion fails, nothing changes: the original
file is used exactly as before.

It works by wrapping three functions of `uploads` while the module runs, and putting them back in
stop(). A module: after a change, POST /modules/markitdown_uploads/reload - never a restart.
"""

import threading

import uploads

CONVERT = frozenset("pdf docx xlsx pptx xls".split())

_lock = threading.Lock()


def _sidecar(upload_id):
    p = uploads.path_of(upload_id)
    if p is None:
        return None
    md = p.with_suffix(".md")
    return md if md.is_file() else None


class Module:
    def initialize(self, ctx):
        self.ctx = ctx
        self.max_chars = int(ctx.config["max_chars"])
        self.stats = {"files": 0, "bytes_in": 0, "chars_out": 0, "failed": 0}
        self._md = None
        self._orig = {n: getattr(uploads, n) for n in ("save", "prompt_for_agent", "inline_text")}
        uploads.save = self._save
        uploads.prompt_for_agent = self._prompt_for_agent
        uploads.inline_text = self._inline_text
        ctx.add_cleanup(self._restore)
        ctx.register_command("markitdown-stats", lambda arg: self.report(), "How many attached files were converted to text")

    def _restore(self):
        for n, fn in self._orig.items():
            setattr(uploads, n, fn)

    def stop(self):
        self._restore()

    def report(self) -> dict:
        s = dict(self.stats)
        # Rough guide: about 4 characters per token, and a raw file costs roughly its size in tokens' worth of reading.
        s["approx_tokens_in_text"] = s["chars_out"] // 4
        return s

    def _converter(self):
        with _lock:
            if self._md is None:
                from markitdown import MarkItDown
                self._md = MarkItDown(enable_plugins=False)
            return self._md

    def _save(self, data, filename=""):
        info = self._orig["save"](data, filename)
        ext = info["id"].rsplit(".", 1)[-1]
        if ext in CONVERT:
            try:
                p = uploads.path_of(info["id"])
                text = (self._converter().convert(str(p)).text_content or "").strip()
                if text:
                    if len(text) > self.max_chars:
                        text = text[: self.max_chars] + "\n\n[... text cut here to keep it short ...]"
                    p.with_suffix(".md").write_text(text, "utf-8")
                    self.stats["files"] += 1
                    self.stats["bytes_in"] += len(data)
                    self.stats["chars_out"] += len(text)
            except Exception as e:  # never block an upload because the conversion failed
                self.stats["failed"] += 1
                self.ctx.log.warning("could not convert %s: %s", info["id"], e)
        return info

    def _prompt_for_agent(self, prompt, ids):
        out = self._orig["prompt_for_agent"](prompt, ids)
        notes = []
        for i in ids or []:
            md = _sidecar(i)
            if md:
                out = out.replace(str(uploads.path_of(i)), str(md))
                notes.append(md.name)
        if notes:
            out += ("\n\n(The .md file(s) above are plain-text versions of the attached documents, already converted - "
                    "read them directly; don't open the original files.)")
        return out

    def _inline_text(self, ids, limit=60_000):
        plain, parts = [], []
        for i in ids or []:
            md = _sidecar(i)
            if md:
                parts.append(f"[Attached file {md.name}, converted to text]\n" + md.read_text("utf-8", errors="replace")[:limit])
            else:
                plain.append(i)
        rest = self._orig["inline_text"](plain, limit)
        return "\n\n".join(x for x in parts + [rest] if x)
