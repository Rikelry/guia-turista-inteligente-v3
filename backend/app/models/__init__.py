"""Models SQLAlchemy (tabelas). Os schemas Pydantic, em app/schemas, são os contratos da API."""

from app.models.base import Base
from app.models.roteiro import Roteiro
from app.models.usuario import Usuario

__all__ = ["Base", "Roteiro", "Usuario"]
