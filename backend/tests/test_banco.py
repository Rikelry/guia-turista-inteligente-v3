"""Models e persistência relacional.

Rodam em SQLite por padrão. Com TEST_DATABASE_URL, rodam também no PostgreSQL:
    TEST_DATABASE_URL=postgresql://guia:guia@localhost:5433/guia_test pytest tests/test_banco.py
Use um banco só de testes: as tabelas são apagadas e recriadas.
"""

import asyncio
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select

from app.core.config import Settings, obter_settings
from app.core.database import abrir_sessao, obter_engine
from app.main import criar_app
from app.models import Base, Roteiro, Usuario
from app.schemas.auth import UsuarioPerfil
from app.services import roteiro_repository, storage_service
from tests.conftest import ROTEIRO_PADRAO

URL_POSTGRES = os.environ.get("TEST_DATABASE_URL", "")


@pytest.fixture(
    params=[
        "sqlite",
        pytest.param(
            "postgres",
            marks=pytest.mark.skipif(not URL_POSTGRES, reason="TEST_DATABASE_URL não definida"),
        ),
    ]
)
def banco(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[None]:
    url = URL_POSTGRES if request.param == "postgres" else f"sqlite:///{tmp_path / 'teste.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    obter_settings.cache_clear()
    engine = obter_engine()
    if request.param == "sqlite":
        # O SQLite só confere chaves estrangeiras quando pedido.
        event.listen(engine, "connect", lambda con, _: con.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)
    engine.dispose()


def _perfil(user_id: str, nome: str = "Ana") -> UsuarioPerfil:
    return UsuarioPerfil(user_id=user_id, nome=nome, tipo="google")


@pytest.mark.parametrize("prefixo", ["postgres://", "postgresql://"])
@pytest.mark.parametrize("variavel", ["DATABASE_URL", "POSTGRES_URL"])
def test_url_do_provedor_recebe_o_driver(
    monkeypatch: pytest.MonkeyPatch, prefixo: str, variavel: str
) -> None:
    monkeypatch.setenv(variavel, f"{prefixo}u:s@db:5432/app")
    assert Settings().database_url == "postgresql+psycopg://u:s@db:5432/app"


def test_fluxo_completo_pela_api(
    banco: None, client: TestClient, usuario_google: dict[str, str], tmp_path: Path
) -> None:
    criado = client.post("/api/v1/roteiros/planejar", json=ROTEIRO_PADRAO, headers=usuario_google)
    assert criado.status_code == 200
    rid = criado.json()["id"]

    with abrir_sessao() as sessao:
        linha = sessao.get_one(Roteiro, rid)
        assert linha.usuario_id == usuario_google["X-User-Id"]
        assert linha.usuario.email == "ana@exemplo.com"
        assert linha.dias_estadia == ROTEIRO_PADRAO["dias_estadia"]
    assert not (tmp_path / "viagens.json").exists()

    atrativo = criado.json()["atrativos"][0]["id"]
    r = client.patch(
        f"/api/v1/roteiros/{rid}/visitas",
        json={"atrativo_id": atrativo, "visitado": True},
        headers=usuario_google,
    )
    assert r.status_code == 200
    (salvo,) = client.get("/api/v1/roteiros/minhas-viagens", headers=usuario_google).json()
    assert next(a for a in salvo["atrativos"] if a["id"] == atrativo)["visitado"] is True

    assert client.delete(f"/api/v1/roteiros/{rid}", headers=usuario_google).status_code == 204
    assert client.delete(f"/api/v1/roteiros/{rid}", headers=usuario_google).status_code == 404


def test_visitante_nao_grava_no_banco(
    banco: None, client: TestClient, visitante: dict[str, str]
) -> None:
    client.post("/api/v1/roteiros/planejar", json=ROTEIRO_PADRAO, headers=visitante)
    assert len(client.get("/api/v1/roteiros/minhas-viagens", headers=visitante).json()) == 1
    assert roteiro_repository.contar() == 0


def test_um_usuario_nao_acessa_roteiro_de_outro(banco: None) -> None:
    for uid in ("ana", "bia"):
        roteiro_repository.registrar_usuario(_perfil(uid))
    roteiro_repository.salvar("bia", {"id": "r1"}, 50)
    assert roteiro_repository.listar("ana") == []
    assert roteiro_repository.atualizar("ana", "r1", lambda d: d.update(x=1)) is None
    assert roteiro_repository.remover("ana", "r1") is False
    assert roteiro_repository.listar("bia") == [{"id": "r1"}]


def test_novo_login_atualiza_sem_duplicar_nem_perder_roteiros(banco: None) -> None:
    roteiro_repository.registrar_usuario(_perfil("ana"))
    roteiro_repository.salvar("ana", {"id": "r1"}, 50)
    roteiro_repository.registrar_usuario(_perfil("ana", "Ana Souza"))
    with abrir_sessao() as sessao:
        assert sessao.scalar(select(func.count()).select_from(Usuario)) == 1
        assert sessao.get_one(Usuario, "ana").nome == "Ana Souza"
    assert roteiro_repository.contar() == 1


def test_mantem_so_os_mais_recentes(banco: None) -> None:
    roteiro_repository.registrar_usuario(_perfil("ana"))
    for i in range(4):
        roteiro = {"id": f"r{i}", "criado_em": f"2026-12-0{i + 1}T10:00:00+00:00"}
        roteiro_repository.salvar("ana", roteiro, 3)
    assert [r["id"] for r in roteiro_repository.listar("ana")] == ["r3", "r2", "r1"]


def test_gravacoes_concorrentes(banco: None) -> None:
    roteiro_repository.registrar_usuario(_perfil("ana"))

    async def cenario() -> None:
        await asyncio.gather(
            *(storage_service.salvar_nova_viagem("ana", {"id": f"r{i}"}, True) for i in range(20))
        )

    asyncio.run(cenario())
    assert roteiro_repository.contar() == 20


def test_readyz_com_banco(banco: None, client: TestClient) -> None:
    assert client.get("/readyz").json()["banco"] == "conectado"


def test_banco_fora_do_ar_vira_503(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, token_longo: str
) -> None:
    monkeypatch.setattr(
        obter_settings(), "database_url", "postgresql+psycopg://u:s@127.0.0.1:1/nada"
    )
    assert client.get("/readyz").status_code == 503
    r = client.post("/api/v1/auth/google", json={"credential": token_longo})
    assert r.status_code == 503 and "Banco de dados" in r.json()["detail"]


def test_api_serve_a_spa_sem_encobrir_as_rotas(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "index.html").write_text("<title>SPA</title>", encoding="utf-8")
    monkeypatch.setattr(obter_settings(), "spa_dir", tmp_path)
    with TestClient(criar_app()) as c:
        assert "SPA" in c.get("/").text
        assert c.get("/healthz").json() == {"status": "ok"}
