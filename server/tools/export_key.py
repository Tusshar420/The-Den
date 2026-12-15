"""Print the owner's licence signing key (private, hex) and its public key.

Run on the owner's Mac, from The Den's folder:   .venv/bin/python server/tools/export_key.py
Paste the PRIVATE line into the host's DEN_SIGNING_KEY setting, and nowhere else. Keep it out of chat,
email and git. The PUBLIC line is safe to share: it goes into the installer build (--public-key).
Using the same key keeps every licence already handed out working.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from cryptography.hazmat.primitives import serialization  # noqa: E402

from modules.den_license import license as lic  # noqa: E402

key = lic.signing_key()
raw = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
print("PUBLIC  (share freely):", lic.public_key_b64(key))
print("PRIVATE (host setting DEN_SIGNING_KEY only):", raw.hex())
