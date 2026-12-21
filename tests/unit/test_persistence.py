from __future__ import annotations

from sqlalchemy import create_engine
from sqlmodel import Session, SQLModel

from python_template.adapters.sqlmodel_persistence import SqlModelPersistence
from python_template.persistence.models import GreetingModel
from python_template.ports.persistence_port import GreetingRecord
from tests.helpers import MemoryPersistence


def test_memory_persistence_unit() -> None:
    port = MemoryPersistence()
    saved = port.save(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    assert port.get(saved.id or 0) == saved
    assert port.get(123) is None
    assert port.list() == [saved]


def test_sqlmodel_persistence_unit() -> None:
    engine = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(engine)
    port = SqlModelPersistence(engine)
    saved = port.save(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    expected = GreetingRecord(1, "en", "Ada", "Hello, Ada!")
    assert saved == expected
    assert port.get(1) == expected
    assert port.get(999) is None
    with Session(engine) as session:
        session.add(GreetingModel(id=6, locale="es", name="B", greeting="Hola"))
        session.add(GreetingModel(id=5, locale="en", name="C", greeting="Hi"))
        session.commit()
    assert [row.id for row in port.list()] == [1, 5, 6]
