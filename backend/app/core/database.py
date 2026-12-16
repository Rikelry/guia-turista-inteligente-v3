"""Conexão com o PostgreSQL (SQLAlchemy 2). Só é usada quando DATABASE_URL está definida."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.core.config import obter_settings


@lru_cache
def _criar_engine(url: str) -> Engine:
    # pool_pre_ping descarta conexões que o servidor fechou enquanto estavam ociosas.
    return create_engine(url, pool_pre_ping=True)


def obter_engine() -> Engine:
    return _criar_engine(obter_settings().database_url)


def abrir_sessao() -> Session:
    return Session(obter_engine())


def banco_configurado() -> bool:
    return bool(obter_settings().database_url)


def verificar_conexao() -> None:
    """Lança SQLAlchemyError se o banco não responder (usado pelo /readyz)."""
    with obter_engine().connect() as conexao:
        conexao.execute(text("SELECT 1"))


def fechar_conexoes() -> None:
    if banco_configurado():
        obter_engine().dispose()
