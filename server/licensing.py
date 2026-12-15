"""
The Den's own licence engine (`license.py`, an unchanged copy), wired to the server's database.

The licence list lives in the `kv` table under "licenses", exactly as the engine expects. The
signing key comes from DEN_SIGNING_KEY, passed in through the engine's `key_fn` hook.
"""

from typing import Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import license as engine
from db import Database

LicenseError = engine.LicenseError


class Licensing:
    def __init__(self, db: Database, signing_key_hex: str, public_url: str):
        self._key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(signing_key_hex))
        self.public_key = engine.public_key_b64(self._key)
        self.public_url = public_url
        self.manager = engine.LicenseManager(db.kv_get, db.kv_put, key_fn=lambda: self._key)

    # ------------------------------------------------------------ make
    def create(self, name: str) -> tuple:
        """(record, token) for a new person. Same call the owner's Den makes."""
        return self.manager.create(name, tools="*", expires_days=None, max_offline_days=365,
                                   server_url=self.public_url)

    def remove(self, licence_id: str) -> None:
        self.manager.remove(licence_id)

    def record(self, licence_id: str) -> Optional[dict]:
        return next((r for r in self.manager._all() if r.get("id") == licence_id), None)

    def records(self) -> dict:
        return {r.get("id"): r for r in self.manager._all()}

    def token_for(self, licence_id: str) -> Optional[str]:
        """Rebuild the token from the stored record. Ed25519 signing is deterministic, so this is
        the very same token that was handed out at sign-up."""
        rec = self.record(licence_id)
        return engine.make_token(self._key, rec) if rec else None

    # ------------------------------------------------------------ check
    def read_verified(self, token: str) -> dict:
        """The token's fields, if it was signed by our key. Raises LicenseError otherwise."""
        data = engine.read_token(token)
        engine.verify_token(self.public_key, data)
        return data

    def check(self, token_data: dict, machine: str, version: str) -> dict:
        # ip is always "" - the server never stores an IP address.
        return self.manager.check(token_data, machine, version, "")

    def usage_refusal(self, token_data: dict, machine: str) -> Optional[str]:
        """Why a usage upload is refused ('unknown', 'revoked', 'machine'), or None if it's fine.
        Unlike a check-in, this never locks the licence to a machine."""
        rec = self.record(token_data.get("id"))
        if not rec:
            return "unknown"
        if rec.get("revoked"):
            return "revoked"
        locked_to = rec.get("machine_id")
        if locked_to and locked_to != machine:
            return "machine"
        return None

    # ------------------------------------------------------------ owner actions
    def revoke(self, licence_id: str, revoked: bool) -> bool:
        return self.manager.revoke(licence_id, revoked)

    def reset_computer(self, licence_id: str) -> bool:
        """Forget the locked computer, so the next one to check in is locked in instead."""
        m = self.manager
        with m._lock:
            rows = m._all()
            rec = m._find(rows, licence_id)
            if not rec:
                return False
            rec["machine_id"] = None
            m._save(rows)
            m._seen_at.pop(licence_id, None)
        return True

    @staticmethod
    def status(rec: Optional[dict]) -> str:
        if not rec or rec.get("revoked"):
            return "revoked"
        return "active" if rec.get("last_seen") else "not_activated"


def public_key_for(signing_key_hex: str) -> str:
    return engine.public_key_b64(Ed25519PrivateKey.from_private_bytes(bytes.fromhex(signing_key_hex)))

