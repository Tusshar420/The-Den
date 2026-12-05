"""Print a THROWAWAY licence signing key for local testing (put it in .env as DEN_SIGNING_KEY).

Never use this for the real server: licences signed with it won't work on Dens that were built with
the owner's key. The real server uses the owner's existing key.
"""

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

if __name__ == "__main__":
    raw = Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    print(raw.hex())
