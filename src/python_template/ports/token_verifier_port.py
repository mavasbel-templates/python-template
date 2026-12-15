"""TokenVerifierPort: bearer-token verification (OIDC-shaped)."""

from __future__ import annotations

from typing import Any, Protocol


class TokenVerifierPort(Protocol):
    def verify(self, token: str) -> dict[str, Any]:
        """Return the claims of a valid *token*."""
