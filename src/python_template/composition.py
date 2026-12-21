"""Composition root: the only module that reads the environment and wires adapters."""

from __future__ import annotations

import functools
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from python_template.adapters.env_file_secrets import EnvFileSecrets
from python_template.adapters.file_object_store import FileObjectStore
from python_template.adapters.file_store import FileStore
from python_template.adapters.fixture_completion import FixtureCompletion
from python_template.adapters.hmac_jwt_verifier import HmacJwtVerifier
from python_template.adapters.http_completion import HttpCompletion
from python_template.adapters.json_file_locale import JsonFileLocale
from python_template.adapters.memory_locale import MemoryLocale
from python_template.adapters.memory_object_store import MemoryObjectStore
from python_template.adapters.memory_store import MemoryStore
from python_template.adapters.sqlite_sql import SqliteSql
from python_template.adapters.system_clock import SystemClock
from python_template.adapters.vault_shape_secrets import VaultShapeSecrets
from python_template.application.greetings import GreetingService
from python_template.core.errors import AppError, BadInputError, MissingError
from python_template.core.messages import EN
from python_template.inbound.api import ApiDeps, create_app
from python_template.inbound.api import run as run_api
from python_template.inbound.cli import Deps, fallback_message, run
from python_template.persistence.sqlmodel_persistence import SqlModelPersistence
from python_template.ports.completion_port import CompletionPort
from python_template.ports.locale_port import LocalePort
from python_template.ports.object_store_port import ObjectStorePort
from python_template.ports.secrets_port import SecretsPort
from python_template.ports.sql_port import SqlPort
from python_template.ports.store_port import StorePort
from python_template.ports.token_verifier_port import TokenVerifierPort

LOCALES = Path(__file__).parent / "locales"


@functools.cache
def memory_store() -> MemoryStore:
    """Return the process-wide memory store (it lives as long as the process)."""
    return MemoryStore()


@functools.cache
def memory_objects() -> MemoryObjectStore:
    """Return the process-wide memory object store."""
    return MemoryObjectStore()


def _required(env: Mapping[str, str], name: str) -> str:
    if not env.get(name):
        raise MissingError("error.missing_config", name=name)
    return env[name]


def _timeout(env: Mapping[str, str], name: str) -> float:
    try:
        value = float(_required(env, name))
    except ValueError:
        value = 0.0
    if not value > 0:
        raise BadInputError("error.invalid_config", name=name)
    return value


def _select[T](
    env: Mapping[str, str], name: str, choices: Mapping[str, Callable[[], T]]
) -> T:
    """Build the backend named by *name*; the first choice is the default."""
    choice = env.get(name, next(iter(choices)))
    if choice not in choices:
        raise BadInputError("error.invalid_config", name=name)
    return choices[choice]()


def build(env: Mapping[str, str]) -> Deps:
    """Wire every port from *env*; only the locale is built eagerly."""

    def locale() -> LocalePort:
        choices: dict[str, Callable[[], LocalePort]] = {
            "file": lambda: JsonFileLocale(Path(env.get("LOCALE_DIR") or LOCALES)),
            "memory": lambda: MemoryLocale({"en": EN}),
        }
        return _select(env, "LOCALE_BACKEND", choices)

    def store() -> StorePort:
        choices: dict[str, Callable[[], StorePort]] = {
            "file": lambda: FileStore(Path(_required(env, "STORE_ROOT"))),
            "memory": memory_store,
        }
        return _select(env, "STORE_BACKEND", choices)

    def secrets() -> SecretsPort:
        choices: dict[str, Callable[[], SecretsPort]] = {
            "envfile": lambda: EnvFileSecrets(Path(_required(env, "SECRETS_FILE"))),
            "vault-shape": lambda: VaultShapeSecrets(
                Path(_required(env, "SECRETS_FILE")),
                _required(env, "SECRETS_ALLOWED_PATHS").split(","),
            ),
        }
        return _select(env, "SECRETS_BACKEND", choices)

    def objects() -> ObjectStorePort:
        choices: dict[str, Callable[[], ObjectStorePort]] = {
            "file": lambda: FileObjectStore(Path(_required(env, "OBJECT_ROOT"))),
            "memory": memory_objects,
        }
        return _select(env, "OBJECT_BACKEND", choices)

    def sql() -> SqlPort:
        return SqliteSql(Path(_required(env, "SQL_DATABASE")))

    def tokens() -> TokenVerifierPort:
        return HmacJwtVerifier(
            secrets().get(_required(env, "TOKEN_SECRET_NAME")),
            _required(env, "TOKEN_ISSUER"),
            _required(env, "TOKEN_AUDIENCE"),
            SystemClock(),
        )

    def completion() -> CompletionPort:
        choices: dict[str, Callable[[], CompletionPort]] = {
            "fixture": lambda: FixtureCompletion(
                Path(_required(env, "COMPLETION_FIXTURE"))
            ),
            "http": lambda: HttpCompletion(
                _required(env, "COMPLETION_URL"), _timeout(env, "COMPLETION_TIMEOUT")
            ),
        }
        return _select(env, "COMPLETION_BACKEND", choices)

    return Deps(
        locale(), _accepted(env), store, secrets, objects, sql, tokens, completion
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Console entry point: wire from the process environment and run."""
    try:
        deps = build(os.environ)
    except AppError as error:
        print(fallback_message(error), file=sys.stderr)
        return error.exit_code
    return run(argv, deps)


def _accepted(env: Mapping[str, str]) -> list[str]:
    return [env[name] for name in ("APP_LOCALE", "LC_ALL", "LANG") if name in env]


def build_greetings(env: Mapping[str, str]) -> GreetingService:
    """Wire the greeting use case with SQLModel persistence and the locale port."""
    from sqlalchemy import create_engine

    database_url = _required(env, "DATABASE_URL")
    engine = create_engine(database_url)
    locale_env = {"LOCALE_BACKEND": env.get("LOCALE_BACKEND", "file")}
    if env.get("LOCALE_DIR"):
        locale_env["LOCALE_DIR"] = env["LOCALE_DIR"]
    return GreetingService(
        persistence=SqlModelPersistence(engine),
        locale=build(locale_env).locale,
        accepted=_accepted(env),
    )


def serve_api(env: Mapping[str, str]) -> None:
    """Console entry point for the FastAPI inbound adapter."""
    service = build_greetings(env)
    app = create_app(ApiDeps(service))
    try:
        port = int(env.get("API_PORT", "8000"))
    except ValueError:
        raise BadInputError("error.invalid_config", name="API_PORT") from None
    run_api(app, port)


def api_main() -> None:
    try:
        serve_api(os.environ)
    except AppError as error:
        print(fallback_message(error), file=sys.stderr)
        raise SystemExit(error.exit_code) from None
