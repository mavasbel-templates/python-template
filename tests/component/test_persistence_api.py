from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlmodel import SQLModel

from python_template.adapters.memory_locale import MemoryLocale
from python_template.application.greetings import GreetingService
from python_template.composition import api_main, build_greetings, serve_api
from python_template.core.errors import BadInputError, DeniedError, MissingError
from python_template.core.messages import EN
from python_template.inbound.api import ApiDeps, create_app
from python_template.persistence.sqlmodel_persistence import SqlModelPersistence
from python_template.ports.persistence_port import GreetingRecord, PersistencePort
from tests.helpers import MemoryPersistence

ES = {"greeting": "¡Hola, {name}!", "error.blank_name": "error: nombre vacío"}


def service(
    port: PersistencePort, accepted: list[str] | None = None
) -> GreetingService:
    return GreetingService(
        persistence=port,
        locale=MemoryLocale({"en": EN, "es": ES}),
        accepted=accepted or [],
    )


class FailingPersistence:
    def save(self, record: GreetingRecord) -> GreetingRecord:
        raise MissingError("error.database_unreachable")

    def get(self, record_id: int) -> GreetingRecord | None:
        raise DeniedError("error.token_rejected", reason="signature")

    def list(self) -> list[GreetingRecord]:
        raise BadInputError("error.sql_failed", detail="boom")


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
    app = create_app(ApiDeps(service(MemoryPersistence())))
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
    assert client.get("/greetings/99").json() == {"detail": "error.not_found"}
    assert client.get("/greetings/99").status_code == 404
    blank = client.post("/greetings", json={"name": "   "})
    assert blank.status_code == 422
    assert blank.json() == {"detail": "error.blank_name"}
    assert client.post("/greetings", json={}).status_code == 422
    assert (
        client.post("/greetings", json={"name": "Ada", "locale": "es"}).json()[
            "greeting"
        ]
        == "¡Hola, Ada!"
    )
    assert client.post("/greetings", json={"name": "Ada"}).json()["locale"] == "en"


def test_fastapi_uses_configured_locale() -> None:
    app = create_app(ApiDeps(service(MemoryPersistence(), accepted=["es"])))
    client = TestClient(app)
    assert client.post("/greetings", json={"name": "Ada"}).json()["locale"] == "es"


@pytest.mark.parametrize(
    ("method", "path", "body", "status", "detail"),
    [
        ("post", "/greetings", {"name": "Ada"}, 503, "error.database_unreachable"),
        ("get", "/greetings/1", None, 403, "error.token_rejected"),
        ("get", "/greetings", None, 422, "error.sql_failed"),
    ],
)
def test_fastapi_maps_domain_errors(
    method: str, path: str, body: dict[str, str] | None, status: int, detail: str
) -> None:
    """UC-PY-API-N1: domain errors map to explicit HTTP status and JSON body."""
    client = TestClient(create_app(ApiDeps(service(FailingPersistence()))))
    call: Callable[..., object] = getattr(client, method)
    response = call(path) if body is None else call(path, json=body)
    assert response.status_code == status  # type: ignore[attr-defined]
    assert response.json() == {"detail": detail}  # type: ignore[attr-defined]


def test_api_main_requires_database(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as caught:
        api_main()
    assert caught.value.code == 3
    assert capsys.readouterr().err == "error: missing configuration: DATABASE_URL\n"


def test_api_main_rejects_invalid_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("API_PORT", "not-a-port")
    with pytest.raises(SystemExit) as caught:
        api_main()
    assert caught.value.code == 2


def test_serve_api_rejects_invalid_port() -> None:
    with pytest.raises(BadInputError):
        serve_api({"DATABASE_URL": "sqlite:///:memory:", "API_PORT": "not-a-port"})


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


def test_build_greetings_honours_locale_dir(tmp_path: Path) -> None:
    (tmp_path / "es.json").write_text('{"greeting": "¡Hola, {name}!"}')
    service = build_greetings(
        {
            "DATABASE_URL": "sqlite:///:memory:",
            "LOCALE_DIR": str(tmp_path),
            "APP_LOCALE": "es",
        }
    )
    assert service.locale.negotiate(service.accepted) == "es"
    assert service.locale.translate("es", "greeting", {"name": "Ada"}) == "¡Hola, Ada!"
