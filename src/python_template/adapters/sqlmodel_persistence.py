"""SQLModel persistence adapter implementing PersistencePort."""

from __future__ import annotations

from sqlalchemy import Engine
from sqlmodel import Session, select

from python_template.persistence.models import GreetingModel
from python_template.ports.persistence_port import GreetingRecord


def _record(row: GreetingModel) -> GreetingRecord:
    assert row.id is not None
    return GreetingRecord(row.id, row.locale, row.name, row.greeting)


class SqlModelPersistence:
    """Repository/DAO over a SQLModel engine behind the persistence port."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def save(self, record: GreetingRecord) -> GreetingRecord:
        row = GreetingModel(
            locale=record.locale, name=record.name, greeting=record.greeting
        )
        with Session(self._engine) as session:
            session.add(row)
            session.commit()
            session.refresh(row)
            return _record(row)

    def get(self, record_id: int) -> GreetingRecord | None:
        with Session(self._engine) as session:
            row = session.get(GreetingModel, record_id)
            return None if row is None else _record(row)

    def list(self) -> list[GreetingRecord]:
        with Session(self._engine) as session:
            rows = session.exec(select(GreetingModel)).all()
            records = [_record(row) for row in rows]
            return sorted(records, key=lambda record: _identifier(record))


def _identifier(record: GreetingRecord) -> int:
    assert record.id is not None
    return record.id
