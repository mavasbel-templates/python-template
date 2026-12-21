"""SQLModel table entity; stays in the persistence layer."""

from __future__ import annotations

from sqlmodel import Field, SQLModel


class GreetingModel(SQLModel, table=True):
    """ORM entity mapped to the greetings table."""

    __tablename__ = "greetings"

    id: int | None = Field(default=None, primary_key=True)
    locale: str = Field(max_length=16)
    name: str = Field(max_length=200)
    greeting: str = Field(max_length=400)
