import enum

from sqlalchemy import Enum


def str_enum(e: type[enum.Enum]) -> Enum:
    """VARCHAR-backed enum (no native PG enum type) — keeps Alembic migrations trivial;
    value validation lives in Python/Pydantic, not the database."""
    return Enum(
        e,
        name=e.__name__.lower(),
        native_enum=False,
        length=32,
        values_callable=lambda x: [m.value for m in x],
    )
