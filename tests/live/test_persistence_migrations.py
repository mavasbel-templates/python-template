from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine

from python_template.adapters.sqlmodel_persistence import SqlModelPersistence
from python_template.ports.persistence_port import GreetingRecord


def test_alembic_upgrade_and_sqlmodel_adapter(tmp_path: Path) -> None:
    """UC-PY-PERSIST-MIGRATE-01."""
    database = tmp_path / "live.db"
    config = Config(str(Path(__file__).parents[2] / "persistence" / "alembic.ini"))
    config.set_main_option(
        "script_location", str(Path(__file__).parents[2] / "persistence" / "migrations")
    )
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database}")
    command.upgrade(config, "head")
    port = SqlModelPersistence(create_engine(f"sqlite:///{database}"))
    saved = port.save(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    assert port.get(saved.id or 0) == saved
    command.downgrade(config, "base")
