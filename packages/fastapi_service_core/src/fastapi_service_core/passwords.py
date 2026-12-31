import hashlib
import hmac
import secrets

PASSWORD_ITERATIONS = 310_000
PASSWORD_SALT_BYTES = 16
PASSWORD_HASH_BYTES = 32


def hash_password(password: str) -> tuple[str, str]:
    salt = secrets.token_bytes(PASSWORD_SALT_BYTES)
    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt,
        PASSWORD_ITERATIONS,
        dklen=PASSWORD_HASH_BYTES,
    )
    return salt.hex(), hashed.hex()


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    try:
        salt_bytes = bytes.fromhex(salt)
        expected_bytes = bytes.fromhex(expected_hash)
    except ValueError:
        return False
    if len(salt_bytes) != PASSWORD_SALT_BYTES or len(expected_bytes) != PASSWORD_HASH_BYTES:
        return False
    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt_bytes,
        PASSWORD_ITERATIONS,
        dklen=PASSWORD_HASH_BYTES,
    )
    return hmac.compare_digest(actual, expected_bytes)
