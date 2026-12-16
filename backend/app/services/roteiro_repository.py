"""Acesso às tabelas `usuarios` e `roteiros`. Toda consulta filtra pelo dono do roteiro.

Funções síncronas: o storage_service as executa em threads para não travar o event loop.
"""

from collections.abc import Callable
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select

from app.core.database import abrir_sessao
from app.models import Roteiro, Usuario
from app.schemas.auth import UsuarioPerfil


def registrar_usuario(perfil: UsuarioPerfil) -> None:
    """Cria o usuário no primeiro login e atualiza nome, e-mail e foto nos seguintes."""
    with abrir_sessao() as sessao, sessao.begin():
        sessao.merge(
            Usuario(id=perfil.user_id, nome=perfil.nome, email=perfil.email, foto=perfil.foto)
        )


def listar(user_id: str) -> list[dict[str, Any]]:
    consulta = (
        select(Roteiro.dados)
        .where(Roteiro.usuario_id == user_id)
        .order_by(Roteiro.criado_em.desc())
    )
    with abrir_sessao() as sessao:
        return list(sessao.scalars(consulta))


def salvar(user_id: str, roteiro: dict[str, Any], limite: int) -> None:
    criado_em = roteiro.get("criado_em")
    with abrir_sessao() as sessao, sessao.begin():
        sessao.add(
            Roteiro(
                id=roteiro["id"],
                usuario_id=user_id,
                origem=(roteiro.get("origem") or {}).get("nome"),
                destino=(roteiro.get("destino") or {}).get("nome"),
                dias_estadia=roteiro.get("dias_estadia"),
                criado_em=datetime.fromisoformat(criado_em) if criado_em else datetime.now(UTC),
                dados=roteiro,
            )
        )
        sessao.flush()
        # Mantém só os mais recentes de cada usuário.
        antigos = list(
            sessao.scalars(
                select(Roteiro.id)
                .where(Roteiro.usuario_id == user_id)
                .order_by(Roteiro.criado_em.desc())
                .offset(limite)
            )
        )
        if antigos:
            sessao.execute(delete(Roteiro).where(Roteiro.id.in_(antigos)))


def atualizar(
    user_id: str, roteiro_id: str, alterar: Callable[[dict[str, Any]], None]
) -> dict[str, Any] | None:
    """Aplica `alterar` ao roteiro, com a linha bloqueada. None se não existir ou for de outro."""
    consulta = (
        select(Roteiro)
        .where(Roteiro.id == roteiro_id, Roteiro.usuario_id == user_id)
        .with_for_update()
    )
    with abrir_sessao() as sessao, sessao.begin():
        linha = sessao.scalar(consulta)
        if linha is None:
            return None
        dados = deepcopy(linha.dados)
        alterar(dados)
        linha.dados = dados
        return dados


def remover(user_id: str, roteiro_id: str) -> bool:
    with abrir_sessao() as sessao, sessao.begin():
        resultado = sessao.execute(
            delete(Roteiro).where(Roteiro.id == roteiro_id, Roteiro.usuario_id == user_id)
        )
        return resultado.rowcount > 0


def contar() -> int:
    with abrir_sessao() as sessao:
        return sessao.scalar(select(func.count()).select_from(Roteiro)) or 0
