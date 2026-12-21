from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlmodel import SQLModel

from python_template.adapters.memory_locale import MemoryLocale
from python_template.application.greetings import GreetingService
from python_template.core.errors import MissingError
from python_template.core.greeter import BlankNameError
from python_template.core.messages import EN
from python_template.persistence.mappers import to_model, to_record
from python_template.persistence.models import GreetingModel
from python_template.persistence.sqlmodel_persistence import SqlModelPersistence
from python_template.ports.persistence_port import GreetingRecord
from tests.helpers import MemoryPersistence


def test_memory_persistence_unit() -> None:
    port = MemoryPersistence()
    saved = port.save(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    assert port.get(saved.id or 0) == saved
    assert port.get(123) is None
    assert port.list() == [saved]


def test_mapper_round_trip() -> None:
    row = to_model(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    assert (row.locale, row.name, row.greeting) == ("en", "Ada", "Hello, Ada!")
    stored = GreetingModel(id=3, locale="es", name="B", greeting="Hola")
    assert to_record(stored) == GreetingRecord(3, "es", "B", "Hola")


def test_sqlmodel_persistence_unit() -> None:
    engine = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(engine)
    port = SqlModelPersistence(engine)
    saved = port.save(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    expected = GreetingRecord(1, "en", "Ada", "Hello, Ada!")
    assert saved == expected
    assert port.get(1) == expected
    assert port.get(999) is None
    port.save(GreetingRecord(None, "es", "B", "Hola"))
    assert [row.id for row in port.list()] == [1, 2]


def test_sqlmodel_persistence_missing_table_is_missing_error() -> None:
    engine = create_engine("sqlite:///:memory:")
    port = SqlModelPersistence(engine)
    record = GreetingRecord(None, "en", "Ada", "Hello, Ada!")
    for call in (lambda: port.save(record), lambda: port.get(1), port.list):
        with pytest.raises(MissingError) as caught:
            call()
        assert caught.value.key == "error.database_unreachable"


def test_sqlmodel_persistence_wraps_sqlalchemy_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("down"))

    engine = create_engine("sqlite:///:memory:")
    port = SqlModelPersistence(engine)
    monkeypatch.setattr(
        "python_template.persistence.sqlmodel_persistence.Session", fail
    )
    with pytest.raises(MissingError) as caught:
        port.list()
    assert caught.value.key == "error.database_unreachable"


def test_greeting_service_positive() -> None:
    service = GreetingService(
        persistence=MemoryPersistence(),
        locale=MemoryLocale({"en": EN, "es": {"greeting": "¡Hola, {name}!"}}),
    )
    created = service.create("  Ada ")
    assert created == GreetingRecord(1, "en", "Ada", "Hello, Ada!")
    spanish = service.create("Ada", "es")
    assert (spanish.locale, spanish.greeting) == ("es", "¡Hola, Ada!")
    assert service.get(1) == created
    assert service.get(99) is None
    assert service.list() == [created, spanish]


def test_greeting_service_negative_blank_name() -> None:
    service = GreetingService(MemoryPersistence(), MemoryLocale({"en": EN}))
    with pytest.raises(BlankNameError):
        service.create("   ")
    assert service.list() == []


def test_greeting_service_accepted_languages() -> None:
    service = GreetingService(
        persistence=MemoryPersistence(),
        locale=MemoryLocale(
            {
                "en": EN,
                "es": {"greeting": "¡Hola, {name}!", "error.blank_name": "malo"},
            }
        ),
        accepted=["es"],
    )
    assert service.create("Ada").locale == "es"
    assert service.create("Ada", "en").locale == "en"
