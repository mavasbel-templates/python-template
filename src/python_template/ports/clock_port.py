"""ClockPort: the current time."""

from __future__ import annotations

from typing import Protocol


class ClockPort(Protocol):
    def now(self) -> float:
        """Return the current time in seconds since the Unix epoch."""
