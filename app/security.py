"""Password hashing."""
import bcrypt

BCRYPT_ROUNDS = 12
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72  # bcrypt cannot use more than this


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


# Checked when an email is unknown, so a login attempt takes equally long either way.
_DUMMY_HASH = hash_password("not a real password")


def verify_password(password: str, password_hash: str | None) -> bool:
    encoded = password.encode()
    if len(encoded) > MAX_PASSWORD_BYTES:
        return False
    matches = bcrypt.checkpw(encoded, (password_hash or _DUMMY_HASH).encode())
    return matches and password_hash is not None
