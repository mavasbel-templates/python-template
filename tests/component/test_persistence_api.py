from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlmodel import SQLModel

from python_template.adapters.sqlmodel_persistence import SqlModelPersistence
from python_template.composition import api_main
from python_template.core.errors import MissingError
from python_template.inbound.api import ApiDeps, create_app
from python_template.ports.persistence_port import GreetingRecord
from tests.helpers import MemoryPersistence


def test_memory_persistence_contract() -> None:
    """UC-PY-PERSIST-01."""
    port = MemoryPersistence()
    saved = port.save(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    assert saved.id == 1
    assert port.get(1) == saved
    assert port.get(99) is None
    assert port.list() == [saved]


def test_sqlmodel_persistence_contract(tmp_path: Path) -> None:
    """UC-PY-PERSIST-02."""
    engine = create_engine(f"sqlite:///{tmp_path / 'unit.db'}")
    SQLModel.metadata.create_all(engine)
    port = SqlModelPersistence(engine)
    saved = port.save(GreetingRecord(None, "es", "Ada", "¡Hola, Ada!"))
    assert saved.id == 1
    assert port.get(1) == saved
    assert port.get(99) is None
    assert port.list() == [saved]


def test_fastapi_positive_and_negative() -> None:
    """UC-PY-API-01 / N1."""
    app = create_app(ApiDeps(MemoryPersistence()))
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    created = client.post("/greetings", json={"name": "Ada", "locale": "en"})
    assert created.status_code == 201
    assert created.json() == {
        "id": 1,
        "locale": "en",
        "name": "Ada",
        "greeting": "Hello, Ada!",
    }
    assert client.get("/greetings/1").json()["name"] == "Ada"
    assert client.get("/greetings").json()[0]["id"] == 1
    assert client.get("/greetings/99").status_code == 404
    assert client.post("/greetings", json={"name": "   "}).status_code == 422
    assert (
        client.post("/greetings", json={"name": "Ada", "locale": "es"}).json()[
            "greeting"
        ]
        == "¡Hola, Ada!"
    )


def test_api_main_requires_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(MissingError):
        api_main()


def test_api_main_runs_uvicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[object, str, int]] = []
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("API_PORT", "9001")
    import uvicorn

    monkeypatch.setattr(
        uvicorn, "run", lambda app, host, port: calls.append((app, host, port))
    )
    api_main()
    assert calls[0][1:] == ("127.0.0.1", 9001)
