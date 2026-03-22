from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=0)


class ChatRequest(BaseModel):
    """`message` é a pergunta atual; `history` são mensagens anteriores (ordem cronológica), sem incluir `message`."""

    message: str
    history: list[ChatMessage] | None = None


class ChatResponse(BaseModel):
    reply: str
    map_payload: dict[str, Any] | None = Field(
        default=None,
        description="Opcional: dados para o Streamlit desenhar o mapa PyDeck (como na roteirização).",
    )
