"""/api/v1/chat: diálogo multilíngue com a IA para construir o roteiro."""

from fastapi import APIRouter, Request

from app.core.dependencies import UsuarioAtivo
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import responder_chat
from app.services.gemini_service import selecionar_idioma, selecionar_idioma_cabecalho

router = APIRouter(prefix="/api/v1/chat", tags=["Chat IA"])


@router.post("/mensagem", response_model=ChatResponse, summary="Próxima resposta da IA no diálogo")
async def mensagem(payload: ChatRequest, request: Request, _usuario: UsuarioAtivo) -> ChatResponse:
    # O idioma explícito do corpo vence; senão vale o Accept-Language propagado pela SPA.
    idioma = (
        selecionar_idioma(payload.idioma)
        if payload.idioma
        else selecionar_idioma_cabecalho(request.headers.get("accept-language"))
    )
    return await responder_chat(payload, idioma)
