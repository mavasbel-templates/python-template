"""FastAPI inbound adapter: framework-neutral use case calls over HTTP."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from python_template.core.errors import AppError
from python_template.core.greeter import clean_name
from python_template.ports.persistence_port import GreetingRecord, PersistencePort


@dataclass(frozen=True)
class ApiDeps:
    persistence: PersistencePort
    locale_tag: str = "en"


class GreetingRequest(BaseModel):
    name: str
    locale: str = "en"


class GreetingResponse(BaseModel):
    id: int
    locale: str
    name: str
    greeting: str


def _response(record: GreetingRecord) -> GreetingResponse:
    assert record.id is not None
    return GreetingResponse(
        id=record.id, locale=record.locale, name=record.name, greeting=record.greeting
    )


def create_app(deps: ApiDeps) -> FastAPI:
    app = FastAPI(title="python-template API")
    persistence = deps.persistence

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/greetings", response_model=GreetingResponse, status_code=201)
    def create_greeting(request: GreetingRequest) -> GreetingResponse:
        try:
            name = clean_name(request.name)
        except AppError as error:
            raise HTTPException(status_code=422, detail=error.key) from error
        greeting = f"Hello, {name}!" if request.locale == "en" else f"¡Hola, {name}!"
        record = persistence.save(GreetingRecord(None, request.locale, name, greeting))
        return _response(record)

    @app.get("/greetings/{record_id}", response_model=GreetingResponse)
    def get_greeting(record_id: int) -> GreetingResponse:
        record = persistence.get(record_id)
        if record is None:
            raise HTTPException(status_code=404, detail="error.not_found")
        return _response(record)

    @app.get("/greetings", response_model=list[GreetingResponse])
    def list_greetings() -> list[GreetingResponse]:
        return [_response(record) for record in persistence.list()]

    return app


def run(app: FastAPI, port: int) -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=port)
