"""Greeting use cases; the boundary shared by FastAPI and other inbound adapters."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from python_template.core.greeter import clean_name
from python_template.ports.locale_port import LocalePort
from python_template.ports.persistence_port import GreetingRecord, PersistencePort


@dataclass(frozen=True)
class GreetingService:
    """Create, read and list greetings through the outbound ports."""

    persistence: PersistencePort
    locale: LocalePort
    accepted: Sequence[str] = ()

    def create(self, name: str, locale: str | None = None) -> GreetingRecord:
        """Validate *name*, render the greeting and persist the record."""
        cleaned = clean_name(name)
        preferred = [locale] if locale else []
        tag = self.locale.negotiate([*preferred, *self.accepted])
        greeting = self.locale.translate(tag, "greeting", {"name": cleaned})
        return self.persistence.save(GreetingRecord(None, tag, cleaned, greeting))

    def get(self, record_id: int) -> GreetingRecord | None:
        """Return one persisted greeting or None."""
        return self.persistence.get(record_id)

    def list(self) -> list[GreetingRecord]:
        """Return every persisted greeting ordered by id."""
        return self.persistence.list()
