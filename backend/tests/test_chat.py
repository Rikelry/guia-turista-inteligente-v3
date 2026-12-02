"""Testes do diálogo multilíngue com a IA (POST /api/v1/chat/mensagem)."""

from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import obter_settings
from app.services import chat_service

URL = "/api/v1/chat/mensagem"


def _usuario(texto: str) -> dict[str, str]:
    return {"papel": "usuario", "texto": texto}


def test_exige_sessao(client: TestClient) -> None:
    r = client.post(URL, json={"mensagens": [_usuario("Olá")]})
    assert r.status_code == 401


def test_contingencia_segue_roteiro_de_perguntas(
    client: TestClient, visitante: dict[str, str]
) -> None:
    r = client.post(URL, json={"mensagens": [_usuario("Quero ir a Piripiri")]}, headers=visitante)
    assert r.status_code == 200
    corpo = r.json()
    assert corpo == {
        "resposta": chat_service.ROTEIRO_CONTINGENCIA["pt-BR"][0],
        "idioma": "pt-BR",
        "fallback": True,
    }

    historico = [
        _usuario("Quero ir a Piripiri"),
        {"papel": "assistente", "texto": corpo["resposta"]},
        _usuario("Tranquilo"),
    ]
    r = client.post(URL, json={"mensagens": historico}, headers=visitante)
    assert r.json()["resposta"] == chat_service.ROTEIRO_CONTINGENCIA["pt-BR"][1]


@pytest.mark.parametrize(
    ("cabecalho", "idioma"),
    [("en-US,en;q=0.9", "en"), ("es-ES", "es"), ("zh-CN,zh;q=0.8", "zh-CN"), ("ar", "ar")],
)
def test_idioma_vem_do_accept_language(
    client: TestClient, visitante: dict[str, str], cabecalho: str, idioma: str
) -> None:
    r = client.post(
        URL,
        json={"mensagens": [_usuario("Hi")]},
        headers={**visitante, "Accept-Language": cabecalho},
    )
    assert r.json()["idioma"] == idioma
    assert r.json()["resposta"] == chat_service.ROTEIRO_CONTINGENCIA[idioma][0]


def test_idioma_do_corpo_vence_o_cabecalho(client: TestClient, visitante: dict[str, str]) -> None:
    r = client.post(
        URL,
        json={"mensagens": [_usuario("Bonjour")], "idioma": "fr"},
        headers={**visitante, "Accept-Language": "en"},
    )
    assert r.json()["idioma"] == "fr"


def test_ultima_mensagem_precisa_ser_do_usuario(
    client: TestClient, visitante: dict[str, str]
) -> None:
    r = client.post(
        URL,
        json={"mensagens": [_usuario("Oi"), {"papel": "assistente", "texto": "Olá"}]},
        headers=visitante,
    )
    assert r.status_code == 422


def test_gemini_recebe_historico_contexto_e_idioma(
    client: TestClient, visitante: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(obter_settings(), "gemini_api_key", "chave-teste")
    recebido: dict[str, Any] = {}

    async def generate_content(**kwargs: Any) -> SimpleNamespace:
        recebido.update(kwargs)
        return SimpleNamespace(text="Day 1: visit **Parque Nacional de Sete Cidades**.")

    falso = SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    )
    monkeypatch.setattr(chat_service, "_cliente", lambda: falso)

    r = client.post(
        URL,
        json={
            "mensagens": [_usuario("Plan my trip, relaxed pace, with my family")],
            "destino": "Piripiri - PI",
            "dias_estadia": 2,
        },
        headers={**visitante, "Accept-Language": "en"},
    )
    corpo = r.json()
    assert corpo["fallback"] is False
    assert corpo["idioma"] == "en"
    # Markdown removido e nome do patrimônio preservado em português.
    assert "Parque Nacional de Sete Cidades" in corpo["resposta"]
    assert "**" not in corpo["resposta"]

    instrucao = recebido["config"].system_instruction
    assert "Always answer in English" in instrucao
    assert "original Portuguese form" in instrucao
    conteudo = recebido["contents"]
    assert "Piripiri - PI" in conteudo[0].parts[0].text
    assert conteudo[-1].role == "user"
