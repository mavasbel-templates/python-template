"""LocalePort: message translation and language negotiation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol


class LocalePort(Protocol):
    def negotiate(self, accepted: Sequence[str]) -> str:
        """Return the best available tag for the accepted languages."""

    def translate(self, tag: str, key: str, values: Mapping[str, str]) -> str:
        """Return message *key* in language *tag* with placeholders filled."""
