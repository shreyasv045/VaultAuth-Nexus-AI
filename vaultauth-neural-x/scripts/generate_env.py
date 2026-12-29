"""Generate secrets once without printing them. Never overwrites an existing .env."""

import base64
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / "backend" / ".env"
text = (root / "backend" / ".env.example").read_text()
text = text.replace("JWT_SECRET=\n", "JWT_SECRET=" + secrets.token_urlsafe(48) + "\n")
text = text.replace(
    "BIOMETRIC_ENCRYPTION_KEY=\n",
    "BIOMETRIC_ENCRYPTION_KEY="
    + base64.b64encode(secrets.token_bytes(32)).decode()
    + "\n",
)
with target.open("x") as output:
    output.write(text)
target.chmod(0o600)
print("Created backend/.env with unique secrets")
