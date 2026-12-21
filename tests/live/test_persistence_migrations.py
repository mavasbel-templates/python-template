from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from python_template.core.errors import MissingError
from python_template.persistence.sqlmodel_persistence import SqlModelPersistence
from python_template.ports.persistence_port import GreetingRecord

ALEMBIC_INI = Path(__file__).parents[2] / "persistence" / "alembic.ini"


def config_for(database: Path) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database}")
    return config


def test_alembic_upgrade_and_sqlmodel_adapter(tmp_path: Path) -> None:
    """UC-PY-PERSIST-MIGRATE-01."""
    database = tmp_path / "live.db"
    config = config_for(database)
    command.upgrade(config, "head")
    tables = inspect(create_engine(f"sqlite:///{database}")).get_table_names()
    assert "greetings" in tables
    port = SqlModelPersistence(create_engine(f"sqlite:///{database}"))
    saved = port.save(GreetingRecord(None, "en", "Ada", "Hello, Ada!"))
    assert port.get(saved.id or 0) == saved
    command.downgrade(config, "base")
    assert (
        "greetings"
        not in inspect(create_engine(f"sqlite:///{database}")).get_table_names()
    )


def test_alembic_x_argument_and_offline_sql(tmp_path: Path) -> None:
    """UC-PY-PERSIST-MIGRATE-01: the documented -x url= path applies cleanly."""
    database = tmp_path / "x-arg.db"
    config = Config(str(ALEMBIC_INI))
    config.cmd_opts = type("Opts", (), {"x": [f"url=sqlite:///{database}"]})()
    command.upgrade(config, "head")
    tables = inspect(create_engine(f"sqlite:///{database}")).get_table_names()
    assert "greetings" in tables

    offline = Config(str(ALEMBIC_INI))
    offline.cmd_opts = type("Opts", (), {"x": ["url=sqlite:///:memory:"]})()
    output = io.StringIO()
    with redirect_stdout(output):
        command.upgrade(offline, "head", sql=True)
    assert "CREATE TABLE greetings" in output.getvalue()


def test_unmigrated_database_raises_missing_error(tmp_path: Path) -> None:
    """UC-PY-PERSIST-N1."""
    port = SqlModelPersistence(create_engine(f"sqlite:///{tmp_path / 'empty.db'}"))
    with pytest.raises(MissingError):
        port.list()
