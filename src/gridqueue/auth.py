"""Bearer-token authentication for the GridQueue API.

Requests carry an HS256 JWT in ``Authorization: Bearer <token>``. The token is verified with the
``JWT_SECRET`` environment variable, must carry an ``exp`` claim, and the caller's user id, tenant and
role are taken from the verified claims only. Client-supplied identity headers are never trusted.
"""

from __future__ import annotations

import argparse
import os
import time

import jwt

from gridqueue.rag import UserContext

JWT_ALGORITHM = "HS256"
MIN_SECRET_BYTES = 32
KNOWN_ROLES = frozenset({"utility_planner", "external_developer", "admin"})
REQUIRED_CLAIMS = ("exp", "sub", "tenant_id", "role")
PLACEHOLDER_SECRETS = frozenset({"change-me", "change-me-in-production", "changeme", "secret"})


class AuthConfigError(RuntimeError):
    """Raised when the server has no usable JWT secret configured."""


class AuthError(Exception):
    """Raised when a request's token is missing, malformed, unverifiable or expired."""


def load_jwt_secret() -> str:
    """Return JWT_SECRET from the environment, refusing missing, placeholder or short secrets."""
    secret = os.environ.get("JWT_SECRET", "")
    if not secret:
        raise AuthConfigError("JWT_SECRET is not set; the API will not serve requests without it.")
    if secret.lower() in PLACEHOLDER_SECRETS:
        raise AuthConfigError("JWT_SECRET is a placeholder value; generate a random secret.")
    if len(secret.encode()) < MIN_SECRET_BYTES:
        raise AuthConfigError(f"JWT_SECRET must be at least {MIN_SECRET_BYTES} bytes long.")
    return secret


def verify_token(token: str, secret: str) -> UserContext:
    """Verify an HS256 JWT and build the caller's identity from its claims."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": list(REQUIRED_CLAIMS)},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Invalid token") from exc

    for claim in ("sub", "tenant_id", "role"):
        if not isinstance(claims.get(claim), str) or not claims[claim]:
            raise AuthError(f"Token claim '{claim}' must be a non-empty string")
    return UserContext(user_id=claims["sub"], tenant_id=claims["tenant_id"], role=claims["role"])


def mint_token(sub: str, tenant_id: str, role: str, secret: str, ttl_seconds: int = 3600) -> str:
    """Issue a short-lived HS256 token. Intended for local development and tests."""
    now = int(time.time())
    payload = {"sub": sub, "tenant_id": tenant_id, "role": role, "iat": now, "exp": now + ttl_seconds}
    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


def main() -> None:
    parser = argparse.ArgumentParser(description="Mint a local development token signed with JWT_SECRET.")
    parser.add_argument("--sub", required=True)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--role", required=True, choices=sorted(KNOWN_ROLES))
    parser.add_argument("--ttl", type=int, default=3600, help="Token lifetime in seconds")
    args = parser.parse_args()
    print(mint_token(args.sub, args.tenant, args.role, load_jwt_secret(), args.ttl))


if __name__ == "__main__":
    main()
