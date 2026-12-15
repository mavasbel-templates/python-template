"""Object-store rule: the entity tag of a body."""

from __future__ import annotations

import hashlib


def etag(body: bytes) -> str:
    """Return the SHA-256 hex digest of *body*."""
    return hashlib.sha256(body).hexdigest()
