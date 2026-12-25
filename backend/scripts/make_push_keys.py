"""Makes our two keys for wicket alerts, and writes them into .env. Once, from backend/:

    uv run python -m scripts.make_push_keys

The public key goes to every browser. The private key signs our alerts: whoever has it can send
alerts in our name. So it is never printed. The server needs the same two lines in its .env.
New keys end all alerts that fans have switched on, so this stops if there are keys already.
"""

import re
from base64 import urlsafe_b64encode

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.config import ENV_FILE


def text(raw: bytes) -> str:
    return urlsafe_b64encode(raw).rstrip(b"=").decode()


def main() -> None:
    env = ENV_FILE.read_text(encoding="utf-8")
    if re.search(r"^VAPID_(PUBLIC|PRIVATE)_KEY=[^\s#]", env, re.MULTILINE):
        print("There are keys in .env already. Nothing changed.")
        return
    key = ec.generate_private_key(ec.SECP256R1())
    public = key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    private = key.private_numbers().private_value.to_bytes(32, "big")
    env = re.sub(r"^VAPID_(PUBLIC|PRIVATE)_KEY=.*\n?", "", env, flags=re.MULTILINE).rstrip("\n")
    env += f"\nVAPID_PUBLIC_KEY={text(public)}\nVAPID_PRIVATE_KEY={text(private)}\n"
    ENV_FILE.write_text(env, encoding="utf-8", newline="\n")
    print("Done: two new lines at the end of .env.")


if __name__ == "__main__":
    main()
