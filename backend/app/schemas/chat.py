"""Contratos do diálogo com a IA para montar o roteiro (POST /api/v1/chat/mensagem)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Estrito(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MensagemChat(_Estrito):
    papel: Literal["usuario", "assistente"]
    texto: Annotated[str, Field(min_length=1, max_length=2000)]


class ChatRequest(_Estrito):
    mensagens: Annotated[list[MensagemChat], Field(min_length=1, max_length=30)]
    idioma: Annotated[str, Field(min_length=2, max_length=20)] | None = None
    # Contexto opcional vindo do roteiro já planejado na tela.
    destino: Annotated[str, Field(min_length=2, max_length=120)] | None = None
    dias_estadia: Annotated[int, Field(ge=1, le=5)] | None = None

    @model_validator(mode="after")
    def ultima_do_usuario(self) -> "ChatRequest":
        if self.mensagens[-1].papel != "usuario":
            raise ValueError("A última mensagem deve ser do usuário.")
        return self


class ChatResponse(BaseModel):
    resposta: str
    idioma: str
    fallback: bool
