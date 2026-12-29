import base64
import json
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class TemplateCipher:
    def __init__(self, key: str):
        self.aes = AESGCM(base64.b64decode(key))

    def encrypt(self, value, owner: str):
        nonce = os.urandom(12)
        ciphertext = self.aes.encrypt(
            nonce, json.dumps(value, allow_nan=False).encode(), owner.encode()
        )
        return {
            "ciphertext": base64.b64encode(ciphertext).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "templateVersion": 1,
            "encryptionVersion": 1,
            "algorithmVersion": "AES-256-GCM",
        }

    def decrypt(self, envelope, owner: str):
        return json.loads(
            self.aes.decrypt(
                base64.b64decode(envelope["nonce"]),
                base64.b64decode(envelope["ciphertext"]),
                owner.encode(),
            )
        )
