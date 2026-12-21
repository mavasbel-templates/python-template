from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from python_template.composition import api_main, serve_api


def test_e2e_api_real_composition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = tmp_path / "api.db"
    config = Config(str(Path(__file__).parents[2] / "persistence" / "alembic.ini"))
    config.set_main_option(
        "script_location", str(Path(__file__).parents[2] / "persistence" / "migrations")
    )
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database}")
    command.upgrade(config, "head")
    captured: list[object] = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: captured.append(app))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database}")
    monkeypatch.setenv("API_PORT", "9002")
    serve_api({"DATABASE_URL": f"sqlite:///{database}", "API_PORT": "9002"})
    client = TestClient(captured[0])  # type: ignore[arg-type]
    response = client.post("/greetings", json={"name": "Ada", "locale": "es"})
    assert client.get("/health").json() == {"status": "ok"}
    assert response.status_code == 201
    assert client.get("/greetings/1").json()["greeting"] == "¡Hola, Ada!"
    assert client.get("/greetings").json()[0]["id"] == 1
    assert client.post("/greetings", json={"name": " "}).status_code == 422
    assert client.get("/greetings/999").status_code == 404
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{database}")
    monkeypatch.setenv("API_PORT", "9003")
    api_main()
