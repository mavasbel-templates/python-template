"""CLI inbound adapter: parses arguments, calls ports, maps errors to exit codes."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass

from python_template.core.completion import CompletionRequest, Message
from python_template.core.errors import AppError, MissingError
from python_template.core.greeter import clean_name
from python_template.core.i18n import render
from python_template.core.messages import EN
from python_template.ports.completion_port import CompletionPort
from python_template.ports.locale_port import LocalePort
from python_template.ports.object_store_port import ObjectStorePort
from python_template.ports.secrets_port import SecretsPort
from python_template.ports.sql_port import SqlPort
from python_template.ports.store_port import StorePort
from python_template.ports.token_verifier_port import TokenVerifierPort


@dataclass(frozen=True)
class Deps:
    """Ports wired by the composition root; factories build on first use."""

    locale: LocalePort
    accepted: Sequence[str]
    store: Callable[[], StorePort]
    secrets: Callable[[], SecretsPort]
    objects: Callable[[], ObjectStorePort]
    sql: Callable[[], SqlPort]
    tokens: Callable[[], TokenVerifierPort]
    completion: Callable[[], CompletionPort]


Handler = Callable[[argparse.Namespace, Deps, str], list[str]]


def _text(data: bytes) -> str:
    return data.decode(errors="replace")


def _greet(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    name = clean_name(args.name)
    return [deps.locale.translate(tag, "greeting", {"name": name})]


def _store_put(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    deps.store().put(args.key, args.value.encode())
    return []


def _store_get(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    value = deps.store().get(args.key)
    if value is None:
        raise MissingError("error.missing_key", key=args.key)
    return [_text(value)]


def _store_delete(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    if not deps.store().delete(args.key):
        raise MissingError("error.missing_key", key=args.key)
    return []


def _store_list(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    return deps.store().list(args.prefix)


def _secret_check(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    return [str(deps.secrets().get(args.name))]


def _object_put(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    objects = deps.objects()
    body = args.body.encode()
    return [objects.put_object(args.bucket, args.key, body, args.content_type)]


def _object_get(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    body, content_type, etag = deps.objects().get_object(args.bucket, args.key)
    found = {"body": _text(body), "content_type": content_type, "etag": etag}
    return [json.dumps(found)]


def _sql_exec(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    return [str(deps.sql().execute(args.sql, args.params))]


def _sql_query(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    return [json.dumps(row) for row in deps.sql().query(args.sql, args.params)]


def _token_verify(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    return [json.dumps(deps.tokens().verify(args.token))]


def _complete(args: argparse.Namespace, deps: Deps, tag: str) -> list[str]:
    messages = (Message("user", args.prompt),)
    request = CompletionRequest(args.model, messages, args.max_tokens)
    return [json.dumps(asdict(deps.completion().complete(request)))]


def build_parser() -> argparse.ArgumentParser:
    """Return the parser; every leaf command accepts `--lang`."""
    parser = argparse.ArgumentParser(prog="python-template")
    commands = parser.add_subparsers(dest="command", required=True)

    def leaf(
        group: argparse._SubParsersAction[argparse.ArgumentParser],
        name: str,
        handler: Handler,
    ) -> argparse.ArgumentParser:
        command = group.add_parser(name)
        command.add_argument("--lang")
        command.set_defaults(handler=handler)
        return command

    def group(name: str) -> argparse._SubParsersAction[argparse.ArgumentParser]:
        return commands.add_parser(name).add_subparsers(dest="action", required=True)

    leaf(commands, "greet", _greet).add_argument("--name", required=True)

    store = group("store")
    put = leaf(store, "put", _store_put)
    put.add_argument("key")
    put.add_argument("value")
    leaf(store, "get", _store_get).add_argument("key")
    leaf(store, "delete", _store_delete).add_argument("key")
    leaf(store, "list", _store_list).add_argument("prefix", nargs="?", default="")

    leaf(group("secret"), "check", _secret_check).add_argument("name")

    objects = group("object")
    object_put = leaf(objects, "put", _object_put)
    object_get = leaf(objects, "get", _object_get)
    for command in (object_put, object_get):
        command.add_argument("bucket")
        command.add_argument("key")
    object_put.add_argument("body")
    object_put.add_argument("--content-type", default="application/octet-stream")

    sql = group("sql")
    for name, handler in (("exec", _sql_exec), ("query", _sql_query)):
        command = leaf(sql, name, handler)
        command.add_argument("sql")
        command.add_argument("params", nargs="*")

    leaf(group("token"), "verify", _token_verify).add_argument("token")

    complete = leaf(commands, "complete", _complete)
    complete.add_argument("--prompt", required=True)
    complete.add_argument("--model", default="example-model")
    complete.add_argument("--max-tokens", type=int, default=256)
    return parser


def fallback_message(error: AppError) -> str:
    """Return the embedded English message for *error*."""
    return render(EN[error.key], error.values)


def run(argv: Sequence[str] | None, deps: Deps) -> int:
    """Run one command; return its exit code."""
    args = build_parser().parse_args(argv)
    preferred = [args.lang] if args.lang else []
    tag = deps.locale.negotiate([*preferred, *deps.accepted])
    try:
        lines = args.handler(args, deps, tag)
    except AppError as error:
        try:
            message = deps.locale.translate(tag, error.key, error.values)
        except AppError:
            message = fallback_message(error)
        print(message, file=sys.stderr)
        return error.exit_code
    for line in lines:
        print(line)
    return 0
