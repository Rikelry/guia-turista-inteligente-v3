"""
ATIVIDADE 07 :: V3 Sistema Viajante com N8N
Testes da entrega multicanal do roteiro (E-mail e WhatsApp) via n8n.

Parte da atividade: 04 - Entrega multicanal do roteiro.
"""

import base64
import json
import logging
import xml.etree.ElementTree as ET
from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import obter_settings
from app.services.dlq_service import listar_incidentes
from tests.conftest import ROTEIRO_PADRAO, provedores_simulados

N8N_URL = "http://n8n.teste/webhook"
SEGREDO = "segredo-n8n-teste"

CHAMADAS_N8N: list[httpx.Request] = []


@pytest.fixture(autouse=True)
def n8n_configurado(monkeypatch: pytest.MonkeyPatch) -> None:
    CHAMADAS_N8N.clear()
    monkeypatch.setattr(obter_settings(), "n8n_webhook_url", N8N_URL)
    monkeypatch.setattr(obter_settings(), "n8n_webhook_secret", SEGREDO)


def _transporte(status_n8n: int) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "n8n.teste":
            CHAMADAS_N8N.append(request)
            return httpx.Response(status_n8n, json={"ok": status_n8n < 400})
        return provedores_simulados(request)

    return handler


@pytest.fixture
def transporte_http() -> Callable[[httpx.Request], httpx.Response]:
    return _transporte(200)


def _planejar(client: TestClient, headers: dict[str, str]) -> dict:
    r = client.post("/api/v1/roteiros/planejar", json=ROTEIRO_PADRAO, headers=headers)
    assert r.status_code == 200
    return r.json()


def _chamadas(webhook: str) -> list[dict]:
    return [json.loads(c.content) for c in CHAMADAS_N8N if c.url.path.endswith(f"/{webhook}")]


def test_email_publica_html_transacional_e_gpx_no_n8n(
    client: TestClient, visitante: dict[str, str], caplog: pytest.LogCaptureFixture
) -> None:
    roteiro = _planejar(client, visitante)
    with caplog.at_level(logging.INFO, logger="app.services.despacho_service"):
        r = client.post(
            f"/api/v1/roteiros/{roteiro['id']}/compartilhar",
            json={"canal": "email", "destinatario": "Ana@Exemplo.com", "nome_destinatario": "Ana"},
            headers=visitante,
        )

    assert r.status_code == 202
    corpo = r.json()
    assert corpo["status"] == "agendado"
    assert corpo["canal"] == "email"
    assert len(corpo["protocolo"]) == 8

    [evento] = _chamadas("turismo-despachar-roteiro")
    requisicao = CHAMADAS_N8N[-1]
    assert requisicao.headers["X-N8N-Webhook-Secret"] == SEGREDO
    assert evento["event_type"] == "turismo.roteiro.despachar"
    dados = evento["data"]
    assert dados["canal"] == "email"
    assert dados["destinatario"] == "ana@exemplo.com"
    assert "Jijoca de Jericoacoara" in dados["assunto"]
    assert dados["html"].startswith("<!doctype html>")
    assert "Olá, Ana!" in dados["html"]

    gpx = base64.b64decode(dados["anexo"]["conteudo_base64"])
    assert ET.fromstring(gpx).tag.endswith("gpx")
    assert dados["anexo"]["nome_arquivo"].endswith(".gpx")

    # Evidência de execução em segundo plano nos logs do FastAPI.
    mensagens = [registro.getMessage() for registro in caplog.records]
    assert any("BackgroundTasks: despacho do roteiro iniciado" in m for m in mensagens)
    assert any("BackgroundTasks: roteiro entregue ao n8n" in m for m in mensagens)


def test_whatsapp_normaliza_numero_e_envia_texto(
    client: TestClient, visitante: dict[str, str]
) -> None:
    roteiro = _planejar(client, visitante)
    r = client.post(
        f"/api/v1/roteiros/{roteiro['id']}/compartilhar",
        json={"canal": "whatsapp", "destinatario": "(86) 99999-0000"},
        headers=visitante,
    )
    assert r.status_code == 202

    [evento] = _chamadas("turismo-despachar-roteiro")
    dados = evento["data"]
    assert dados["destinatario"] == "5586999990000"
    assert "*Teresina" in dados["texto"]
    assert "html" not in dados
    assert "anexo" not in dados


@pytest.mark.parametrize(
    ("canal", "destinatario"),
    [("email", "sem-arroba.com"), ("whatsapp", "1234"), ("whatsapp", "abc-def-ghij")],
)
def test_destinatario_invalido_e_rejeitado(
    client: TestClient, visitante: dict[str, str], canal: str, destinatario: str
) -> None:
    roteiro = _planejar(client, visitante)
    r = client.post(
        f"/api/v1/roteiros/{roteiro['id']}/compartilhar",
        json={"canal": canal, "destinatario": destinatario},
        headers=visitante,
    )
    assert r.status_code == 422
    assert _chamadas("turismo-despachar-roteiro") == []


def test_roteiro_inexistente_retorna_404(client: TestClient, visitante: dict[str, str]) -> None:
    r = client.post(
        "/api/v1/roteiros/nao-existe/compartilhar",
        json={"canal": "email", "destinatario": "ana@exemplo.com"},
        headers=visitante,
    )
    assert r.status_code == 404


class TestN8nForaDoAr:
    @pytest.fixture
    def transporte_http(self) -> Callable[[httpx.Request], httpx.Response]:
        return _transporte(503)

    def test_falha_no_despacho_vai_para_a_dlq_sem_afetar_o_usuario(
        self, client: TestClient, visitante: dict[str, str]
    ) -> None:
        import asyncio

        roteiro = _planejar(client, visitante)
        r = client.post(
            f"/api/v1/roteiros/{roteiro['id']}/compartilhar",
            json={"canal": "email", "destinatario": "ana@exemplo.com"},
            headers=visitante,
        )
        # O usuário recebe o 202 mesmo com o n8n fora do ar (degradação graciosa).
        assert r.status_code == 202

        [incidente] = asyncio.run(listar_incidentes())
        assert incidente.event_type == "turismo.roteiro.despachar"
        assert incidente.payload == {"roteiro_id": roteiro["id"], "canal": "email"}
        assert "503" in incidente.error

        # Tentou o despacho e, depois, o alerta da DLQ para o Telegram.
        assert len(_chamadas("turismo-despachar-roteiro")) == 1
        assert len(_chamadas("turismo-dlq")) == 1
