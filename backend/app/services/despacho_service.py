"""
ATIVIDADE 07 :: V3 Sistema Viajante com N8N
Entrega multicanal do roteiro (E-mail e WhatsApp) via n8n.

Módulo: app.services.despacho_service
Parte da atividade: 04 - Entrega multicanal do roteiro.

Responsabilidades:
    - Montar o e-mail transacional em HTML e o texto curto do WhatsApp.
    - Anexar o roteiro em GPX 1.1 (base64) para o canal de e-mail.
    - Publicar o evento turismo.roteiro.despachar no webhook turismo-despachar-roteiro.
    - Registrar na DLQ qualquer falha de despacho, sem afetar o usuário.

Execução:
    Chamado pelo FastAPI BackgroundTasks depois da resposta HTTP 202.
    O n8n roteia por canal: Gmail/Resend (e-mail) ou API de mensageria (WhatsApp).
"""

import base64
import html
import logging
import traceback
from typing import Any

import httpx

from app.schemas.dlq import RegistroFalhaDLQ
from app.schemas.eventos import EventoIntegracao
from app.services.gpx_service import gerar_gpx, nome_arquivo_gpx
from app.services.incidentes_service import registrar_e_despachar_incidente
from app.services.n8n_service import enviar_evento

logger = logging.getLogger(__name__)

WEBHOOK_DESPACHO = "turismo-despachar-roteiro"
EVENTO_DESPACHO = "turismo.roteiro.despachar"

# Rótulos do e-mail por idioma; idiomas sem tradução usam o inglês.
ROTULOS: dict[str, dict[str, str]] = {
    "pt-BR": {
        "assunto": "Seu roteiro: {origem} → {destino}",
        "saudacao": "Olá, {nome}!",
        "intro": "Aqui está o roteiro que você planejou no Guia do Turista Brasil.",
        "rota": "Rota",
        "clima": "Clima no destino",
        "dias": "{dias} dia(s) de estadia",
        "guia": "Guia do viajante",
        "atrativos": "Atrativos e gastronomia",
        "anexo": "O arquivo GPX em anexo abre no Google Maps, Waze, OsmAnd e GPS veiculares.",
        "rodape": "Mensagem automática enviada a pedido do usuário. Não responda este e-mail.",
        "viajante": "viajante",
    },
    "en": {
        "assunto": "Your itinerary: {origem} → {destino}",
        "saudacao": "Hello, {nome}!",
        "intro": "Here is the itinerary you planned on Guia do Turista Brasil.",
        "rota": "Route",
        "clima": "Weather at destination",
        "dias": "{dias}-day stay",
        "guia": "Traveler's guide",
        "atrativos": "Attractions and food",
        "anexo": "The attached GPX file opens in Google Maps, Waze, OsmAnd and car GPS units.",
        "rodape": "Automatic message sent at the user's request. Please do not reply.",
        "viajante": "traveler",
    },
    "es": {
        "assunto": "Tu itinerario: {origem} → {destino}",
        "saudacao": "¡Hola, {nome}!",
        "intro": "Este es el itinerario que planificaste en Guia do Turista Brasil.",
        "rota": "Ruta",
        "clima": "Clima en el destino",
        "dias": "{dias} día(s) de estancia",
        "guia": "Guía del viajero",
        "atrativos": "Atractivos y gastronomía",
        "anexo": "El archivo GPX adjunto se abre en Google Maps, Waze, OsmAnd y GPS de coche.",
        "rodape": "Mensaje automático enviado a pedido del usuario. No respondas este correo.",
        "viajante": "viajero",
    },
    "fr": {
        "assunto": "Votre itinéraire : {origem} → {destino}",
        "saudacao": "Bonjour, {nome} !",
        "intro": "Voici l'itinéraire que vous avez planifié sur Guia do Turista Brasil.",
        "rota": "Itinéraire",
        "clima": "Météo à destination",
        "dias": "Séjour de {dias} jour(s)",
        "guia": "Guide du voyageur",
        "atrativos": "Attractions et gastronomie",
        "anexo": "Le fichier GPX joint s'ouvre dans Google Maps, Waze, OsmAnd et les GPS.",
        "rodape": "Message automatique envoyé à la demande de l'utilisateur. Ne pas répondre.",
        "viajante": "voyageur",
    },
}


def _rotulos(idioma: str | None) -> dict[str, str]:
    return ROTULOS.get(idioma or "pt-BR") or ROTULOS["en"]


def _resumo_clima(clima: dict[str, Any]) -> str:
    if not clima.get("disponivel"):
        return str(clima.get("condicao", "—"))
    temperatura = clima.get("temperatura_c")
    partes = [str(clima.get("condicao", ""))]
    if temperatura is not None:
        partes.append(f"{temperatura:.0f} °C")
    return " · ".join(p for p in partes if p)


def montar_texto_whatsapp(roteiro: dict[str, Any], nome: str | None = None) -> str:
    """Mensagem curta para WhatsApp (formatação nativa *negrito* do app)."""
    r = _rotulos(roteiro.get("idioma"))
    atrativos = [a["nome"] for a in roteiro.get("atrativos", []) if a.get("tipo") == "atrativo"]
    linhas = [
        r["saudacao"].format(nome=nome or r["viajante"]),
        "",
        f"*{roteiro['origem']['nome']} → {roteiro['destino']['nome']}*",
        f"🛣️ {roteiro['rota']['resumo']}",
        f"🌤️ {_resumo_clima(roteiro['clima'])}",
        f"🗓️ {r['dias'].format(dias=roteiro['dias_estadia'])}",
    ]
    if atrativos:
        linhas += ["", f"*{r['atrativos']}:*", *[f"• {a}" for a in atrativos[:5]]]
    linhas += ["", roteiro.get("guia", "").strip()[:1200]]
    return "\n".join(linhas).strip()


def montar_html_email(roteiro: dict[str, Any], nome: str | None = None) -> str:
    """E-mail transacional com estilos inline (compatível com Gmail e Outlook)."""
    r = _rotulos(roteiro.get("idioma"))
    esc = html.escape
    origem, destino = roteiro["origem"]["nome"], roteiro["destino"]["nome"]
    paragrafos = "".join(
        f'<p style="margin:0 0 10px;line-height:1.55">{esc(p)}</p>'
        for p in roteiro.get("guia", "").split("\n")
        if p.strip()
    )
    itens = "".join(
        f'<li style="margin:0 0 6px"><strong>{esc(a["nome"])}</strong> — {esc(a["descricao"])}</li>'
        for a in roteiro.get("atrativos", [])[:10]
    )
    return f"""<!doctype html>
<html lang="{esc(roteiro.get("idioma", "pt-BR"))}">
<body style="margin:0;padding:0;background:#edf3fc;font-family:Arial,Helvetica,sans-serif;color:#0f172a">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#edf3fc;padding:24px 12px">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border-radius:16px;overflow:hidden">
        <tr><td style="background:#2563eb;color:#ffffff;padding:22px 24px">
          <div style="font-size:13px;letter-spacing:.06em;text-transform:uppercase;opacity:.85">Guia do Turista Brasil</div>
          <div style="font-size:22px;font-weight:bold;margin-top:6px">{esc(origem)} → {esc(destino)}</div>
        </td></tr>
        <tr><td style="padding:22px 24px">
          <p style="margin:0 0 6px;font-size:16px"><strong>{esc(r["saudacao"].format(nome=nome or r["viajante"]))}</strong></p>
          <p style="margin:0 0 18px;color:#475569">{esc(r["intro"])}</p>
          <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f8fafc;border-radius:12px;margin-bottom:18px">
            <tr><td style="padding:12px 14px;font-size:14px">
              <div><strong>{esc(r["rota"])}:</strong> {esc(roteiro["rota"]["resumo"])}</div>
              <div style="margin-top:4px"><strong>{esc(r["clima"])}:</strong> {esc(_resumo_clima(roteiro["clima"]))}</div>
              <div style="margin-top:4px">{esc(r["dias"].format(dias=roteiro["dias_estadia"]))}</div>
            </td></tr>
          </table>
          <h2 style="font-size:17px;margin:0 0 10px">{esc(r["guia"])}</h2>
          {paragrafos}
          <h2 style="font-size:17px;margin:18px 0 10px">{esc(r["atrativos"])}</h2>
          <ul style="padding-left:18px;margin:0 0 16px;font-size:14px;line-height:1.5">{itens}</ul>
          <p style="margin:0;font-size:13px;color:#475569">📎 {esc(r["anexo"])}</p>
        </td></tr>
        <tr><td style="padding:14px 24px;background:#f1f5f9;font-size:12px;color:#64748b">{esc(r["rodape"])}</td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def montar_evento_despacho(
    roteiro: dict[str, Any],
    canal: str,
    destinatario: str,
    request_id: str,
    nome: str | None = None,
) -> EventoIntegracao:
    """Envelope consumido pelo workflow turismo-despachar-roteiro (Switch por canal)."""
    r = _rotulos(roteiro.get("idioma"))
    dados: dict[str, Any] = {
        "roteiro_id": roteiro["id"],
        "canal": canal,
        "destinatario": destinatario,
        "nome_destinatario": nome,
        "idioma": roteiro.get("idioma", "pt-BR"),
        "assunto": r["assunto"].format(
            origem=roteiro["origem"]["nome"], destino=roteiro["destino"]["nome"]
        ),
        "texto": montar_texto_whatsapp(roteiro, nome),
    }
    if canal == "email":
        dados["html"] = montar_html_email(roteiro, nome)
        dados["anexo"] = {
            "nome_arquivo": nome_arquivo_gpx(roteiro),
            "mime_type": "application/gpx+xml",
            "conteudo_base64": base64.b64encode(gerar_gpx(roteiro).encode("utf-8")).decode("ascii"),
        }
    return EventoIntegracao(event_type=EVENTO_DESPACHO, request_id=request_id, data=dados)


async def despachar_roteiro(
    client: httpx.AsyncClient,
    roteiro: dict[str, Any],
    canal: str,
    destinatario: str,
    request_id: str,
    nome: str | None = None,
) -> None:
    """Executado em BackgroundTasks: publica no n8n e, se falhar, registra na DLQ."""
    logger.info(
        "BackgroundTasks: despacho do roteiro iniciado. canal=%s roteiro_id=%s request_id=%s",
        canal,
        roteiro["id"],
        request_id,
    )
    try:
        evento = montar_evento_despacho(roteiro, canal, destinatario, request_id, nome)
        await enviar_evento(client, WEBHOOK_DESPACHO, evento)
    except Exception as exc:
        logger.exception(
            "BackgroundTasks: falha no despacho do roteiro. Encaminhando para a DLQ. "
            "roteiro_id=%s request_id=%s",
            roteiro["id"],
            request_id,
        )
        registro = RegistroFalhaDLQ(
            event_type=EVENTO_DESPACHO,
            request_id=request_id,
            error=str(exc)[:2000] or type(exc).__name__,
            stack_trace=traceback.format_exc(),
            # Sem o destinatário completo: o incidente vai para o Telegram da equipe.
            payload={"roteiro_id": roteiro["id"], "canal": canal},
        )
        await registrar_e_despachar_incidente(client, registro)
        return

    logger.info(
        "BackgroundTasks: roteiro entregue ao n8n. evento=%s canal=%s request_id=%s",
        evento.event_id,
        canal,
        request_id,
    )
