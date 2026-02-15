import hashlib
import string
import random
from app.config import settings

ALPHABET = string.ascii_letters + string.digits  # a-z, A-Z, 0-9


def generate_short_code(url: str, length: int = settings.SHORT_CODE_LENGTH) -> str:
    """Generate a short code using URL hash + random salt for collision avoidance."""
    salt = "".join(random.choices(ALPHABET, k=4))
    hash_input = f"{url}{salt}".encode("utf-8")
    hash_digest = hashlib.sha256(hash_input).hexdigest()

    # Base62 encode the first 12 hex chars
    num = int(hash_digest[:12], 16)
    code = []
    while num and len(code) < length:
        code.append(ALPHABET[num % 62])
        num //= 62

    # Pad if needed
    while len(code) < length:
        code.append(random.choice(ALPHABET))

    return "".join(code)
