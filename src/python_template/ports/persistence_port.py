"""PersistencePort: ORM-neutral persistence contract for greeting records."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class GreetingRecord:
    """Persistence abstraction type; no ORM or framework fields."""

    id: int | None
    locale: str
    name: str
    greeting: str


class PersistencePort(Protocol):
    """Outbound persistence port implemented by ORM adapters and test fakes."""

    def save(self, record: GreetingRecord) -> GreetingRecord:
        """Insert *record* and return it with the assigned id."""

    def get(self, record_id: int) -> GreetingRecord | None:
        """Return the record with *record_id*, or None when absent."""

    def list(self) -> list[GreetingRecord]:
        """Return all records ordered by id."""
