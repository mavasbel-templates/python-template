"""Map between the SQLModel entity and the port's GreetingRecord."""

from __future__ import annotations

from python_template.persistence.models import GreetingModel
from python_template.ports.persistence_port import GreetingRecord


def to_record(row: GreetingModel) -> GreetingRecord:
    """Return the abstraction record for a persisted SQLModel row."""
    assert row.id is not None
    return GreetingRecord(row.id, row.locale, row.name, row.greeting)


def to_model(record: GreetingRecord) -> GreetingModel:
    """Return a new SQLModel entity for *record*; the database assigns the id."""
    return GreetingModel(
        locale=record.locale, name=record.name, greeting=record.greeting
    )
