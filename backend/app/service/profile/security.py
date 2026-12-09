"""Password hashing, JWT handling and logout revocation for SS1 (RNF_SE_1, RF_AUT_3).

Passwords are hashed with Argon2 (salt included in the hash). Access tokens are JWT signed with
JWT_SECRET_KEY and valid for ACCESS_TOKEN_EXPIRE_MINUTES (60). Each token carries the instant it
was issued (`iat`, with sub-second precision). At logout the instant is saved in
`_user.tokens_valid_after` (SDD §4.1): every token of that user issued before it is rejected,
also after a restart of the backend, while a new login issues a valid token.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.config.settings import settings

_password_hash = PasswordHash((Argon2Hasher(),))

# Hash of a random password, verified when the email does not exist so that the response time
# does not reveal which emails are registered.
DUMMY_HASH = _password_hash.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _password_hash.verify(password, hashed)


@dataclass(frozen=True)
class TokenClaims:
    id_user: int
    issued_at: float  # Unix timestamp, with fractions of a second
    expires_at: float  # Unix timestamp


def create_access_token(id_user: int) -> tuple[str, int]:
    """Returns the signed token and its validity in seconds."""
    expires_in = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(id_user),
        # A float keeps the microseconds: a login in the same second as a logout stays valid.
        "iat": now.timestamp(),
        "exp": now + timedelta(seconds=expires_in),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, expires_in


def decode_access_token(token: str) -> TokenClaims | None:
    """Returns the claims of a token with a valid signature that has not expired, otherwise None.

    Whether the token was closed by a logout depends on the user: see `is_revoked`.
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "iat", "exp"]},
        )
        return TokenClaims(int(payload["sub"]), float(payload["iat"]), float(payload["exp"]))
    except (jwt.PyJWTError, ValueError, TypeError):
        return None


def is_revoked(claims: TokenClaims, tokens_valid_after: datetime | None) -> bool:
    """True if the token was issued before the user's last logout (RF_AUT_3)."""
    return tokens_valid_after is not None and claims.issued_at < tokens_valid_after.timestamp()
