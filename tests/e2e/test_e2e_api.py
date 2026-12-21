from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from python_template.composition import api_main, serve_api


def alembic_config(database: Path) -> Config:
    config = Config(str(Path(__file__).parents[2] / "persistence" / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database}")
    return config


def migrated_database(tmp_path: Path) -> str:
    database = tmp_path / "api.db"
    command.upgrade(alembic_config(database), "head")
    return f"sqlite:///{database}"


def test_e2e_api_real_composition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """UC-PY-API-01: FastAPI over SQLModel and Alembic through the composition root."""
    url = migrated_database(tmp_path)
    captured: list[object] = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: captured.append(app))
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("API_PORT", "9002")
    serve_api({"DATABASE_URL": url, "API_PORT": "9002"})
    client = TestClient(captured[0])  # type: ignore[arg-type]
    response = client.post("/greetings", json={"name": "Ada", "locale": "es"})
    assert client.get("/health").json() == {"status": "ok"}
    assert response.status_code == 201
    assert response.json() == {
        "id": 1,
        "locale": "es",
        "name": "Ada",
        "greeting": "¡Hola, Ada!",
    }
    assert client.get("/greetings/1").json()["greeting"] == "¡Hola, Ada!"
    assert client.get("/greetings").json()[0]["id"] == 1
    assert client.post("/greetings", json={"name": " "}).status_code == 422
    assert client.get("/greetings/999").status_code == 404
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("API_PORT", "9003")
    api_main()


def test_e2e_api_negative_config(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """UC-PY-API-N1: missing DATABASE_URL exits 3, bad API_PORT exits 2."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit) as caught:
        api_main()
    assert caught.value.code == 3
    assert capsys.readouterr().err == "error: missing configuration: DATABASE_URL\n"

    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("API_PORT", "bad")
    with pytest.raises(SystemExit) as caught:
        api_main()
    assert caught.value.code == 2
    assert capsys.readouterr().err == "error: invalid configuration: API_PORT\n"


def test_e2e_api_persistence_failure_maps_to_503(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """UC-PY-API-N1: an unmigrated database returns 503 instead of a stack trace."""
    captured: list[object] = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: captured.append(app))
    serve_api({"DATABASE_URL": f"sqlite:///{tmp_path / 'empty.db'}"})
    client = TestClient(captured[0])  # type: ignore[arg-type]
    calls = [
        client.get("/greetings"),
        client.get("/greetings/1"),
        client.post("/greetings", json={"name": "Ada"}),
    ]
    for response in calls:
        assert response.status_code == 503
        assert response.json() == {"detail": "error.database_unreachable"}


def test_e2e_api_locale_dir_and_accepted_language(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """UC-PY-API-01: LOCALE_DIR and APP_LOCALE flow into GreetingService."""
    locales = tmp_path / "locales"
    locales.mkdir()
    (locales / "es.json").write_text('{"greeting": "¡Hola, {name}!"}')
    url = migrated_database(tmp_path)
    captured: list[object] = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: captured.append(app))
    serve_api(
        {
            "DATABASE_URL": url,
            "LOCALE_DIR": str(locales),
            "APP_LOCALE": "es",
        }
    )
    client = TestClient(captured[0])  # type: ignore[arg-type]
    response = client.post("/greetings", json={"name": "Ada"})
    assert response.status_code == 201
    assert response.json()["locale"] == "es"
    assert response.json()["greeting"] == "¡Hola, Ada!"
