"""SQLModel persistence adapter implementing PersistencePort."""

from __future__ import annotations

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from python_template.core.errors import MissingError
from python_template.persistence.mappers import to_model, to_record
from python_template.persistence.models import GreetingModel
from python_template.ports.persistence_port import GreetingRecord


class SqlModelPersistence:
    """Repository/DAO over a SQLModel engine behind the persistence port."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def save(self, record: GreetingRecord) -> GreetingRecord:
        try:
            row = to_model(record)
            with Session(self._engine) as session:
                session.add(row)
                session.commit()
                session.refresh(row)
                return to_record(row)
        except SQLAlchemyError:
            raise MissingError("error.database_unreachable") from None

    def get(self, record_id: int) -> GreetingRecord | None:
        try:
            with Session(self._engine) as session:
                row = session.get(GreetingModel, record_id)
                return None if row is None else to_record(row)
        except SQLAlchemyError:
            raise MissingError("error.database_unreachable") from None

    def list(self) -> list[GreetingRecord]:
        try:
            with Session(self._engine) as session:
                rows = session.exec(select(GreetingModel)).all()
                records = [to_record(row) for row in rows]
                return sorted(records, key=_identifier)
        except SQLAlchemyError:
            raise MissingError("error.database_unreachable") from None


def _identifier(record: GreetingRecord) -> int:
    assert record.id is not None
    return record.id
