"""Password rules and hashing. The page shows the rules as the person types; the server decides.

Passwords are kept only as Argon2 hashes (argon2-cffi's recommended settings): slow to compute on
purpose, so a stolen hash is costly to guess from. Sign-in checks a password against the hash.
"""

import re
import secrets
from functools import cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

PASSWORD_MIN_LENGTH = 12
# Long enough for any passphrase; short enough that hashing can't be used to tie up the server.
PASSWORD_MAX_LENGTH = 256

_RULES = (
    (
        f"At least {PASSWORD_MIN_LENGTH} characters",
        lambda password: len(password) >= PASSWORD_MIN_LENGTH,
    ),
    ("At least one letter", lambda password: re.search(r"[^\W\d_]", password) is not None),
    ("At least one number", lambda password: re.search(r"\d", password) is not None),
)

_hasher = PasswordHasher()


def unmet_password_rules(password: str) -> list[str]:
    """The rules the password doesn't meet yet, as the page words them. Empty when it's good."""
    return [label for label, passes in _RULES if not passes(password)]


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Whether the password matches its stored hash. With no hash (someone who hasn't set a
    password, or no such person at all) it checks against a stand-in instead, so the answer takes
    as long either way and its timing can't tell whether someone has an account."""
    try:
        matches = _hasher.verify(password_hash or _stand_in_hash(), password)
    except VerificationError, InvalidHashError:
        return False
    return matches and password_hash is not None


def needs_rehash(password_hash: str) -> bool:
    """Whether the hash was made with older Argon2 settings, so it's worth making again."""
    return _hasher.check_needs_rehash(password_hash)


@cache
def _stand_in_hash() -> str:
    return _hasher.hash(secrets.token_urlsafe(32))
