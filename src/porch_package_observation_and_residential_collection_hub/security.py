"""API-key authentication and role checks for trusted building operators."""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_VALID_ROLES = frozenset({"admin", "concierge", "collector"})
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class Actor:
    subject: str
    role: str


def actor_dependency(api_keys: dict[str, str]) -> Callable:
    """Build an authentication dependency using configured key-to-role mappings."""
    weak_keys = [key for key in api_keys if not isinstance(key, str) or len(key) < 32]
    if weak_keys:
        raise ValueError("Every configured API key must contain at least 32 characters")
    invalid_roles = set(api_keys.values()) - _VALID_ROLES
    if invalid_roles:
        raise ValueError(f"Unsupported API roles: {', '.join(sorted(invalid_roles))}")
    keys = tuple(api_keys.items())

    def get_actor(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Actor:
        if not keys:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="API authentication is not configured")
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer API key required", headers={"WWW-Authenticate": "Bearer"})
        for configured_key, role in keys:
            if secrets.compare_digest(credentials.credentials, configured_key):
                fingerprint = hashlib.sha256(configured_key.encode("utf-8")).hexdigest()[:12]
                return Actor(subject=f"{role}:{fingerprint}", role=role)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key", headers={"WWW-Authenticate": "Bearer"})

    return get_actor


def role_dependency(actor_dependency_fn: Callable, *allowed_roles: str) -> Callable:
    """Bind a role gate to an application-specific actor dependency."""
    def check_role(actor: Actor = Depends(actor_dependency_fn)) -> Actor:
        if actor.role not in allowed_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return actor
    return check_role
