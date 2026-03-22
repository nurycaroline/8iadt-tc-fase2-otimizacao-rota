from typing import Literal

from pydantic import BaseModel, Field

# O servidor não persiste conversas; o cliente envia `history` a cada requisição.


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=0)


class ChatRequest(BaseModel):
    """`message` é a pergunta atual; `history` são mensagens anteriores (ordem cronológica), sem incluir `message`."""

    message: str
    history: list[ChatMessage] | None = None


class ChatResponse(BaseModel):
    reply: str
