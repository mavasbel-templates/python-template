"""SecretsPort: named secret lookup."""

from __future__ import annotations

from typing import Protocol

from python_template.core.secret import Secret


class SecretsPort(Protocol):
    def get(self, name: str) -> Secret:
        """Return the secret called *name*."""
