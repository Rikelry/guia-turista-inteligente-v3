"""Classe base declarativa compartilhada por todos os models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
