"""FastAPI inbound adapter: translates HTTP requests to application use cases."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from python_template.application.greetings import GreetingService
from python_template.core.errors import AppError
from python_template.ports.persistence_port import GreetingRecord

_ERROR_STATUS: dict[int, int] = {2: 422, 3: 503, 4: 403}


@dataclass(frozen=True)
class ApiDeps:
    greetings: GreetingService


class GreetingRequest(BaseModel):
    name: str
    locale: str | None = None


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
    greetings = deps.greetings

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError) -> JSONResponse:
        status = _ERROR_STATUS.get(error.exit_code, 500)
        return JSONResponse(status_code=status, content={"detail": error.key})

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/greetings", response_model=GreetingResponse, status_code=201)
    def create_greeting(request: GreetingRequest) -> GreetingResponse:
        return _response(greetings.create(request.name, request.locale))

    @app.get("/greetings/{record_id}", response_model=GreetingResponse)
    def get_greeting(record_id: int) -> GreetingResponse:
        record = greetings.get(record_id)
        if record is None:
            raise HTTPException(status_code=404, detail="error.not_found")
        return _response(record)

    @app.get("/greetings", response_model=list[GreetingResponse])
    def list_greetings() -> list[GreetingResponse]:
        return [_response(record) for record in greetings.list()]

    return app


def run(app: FastAPI, port: int) -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=port)
