from collections.abc import Awaitable, Callable
from typing import Any

from .client import GeminiClient


class LLMService:
    """Fachada simples para uso de LLM no sistema."""

    def __init__(self) -> None:
        self._client: GeminiClient | None = None

    def _get_client(self) -> GeminiClient:
        if self._client is None:
            self._client = GeminiClient()
        return self._client

    def generate_llm_response(
        self,
        user_input: str,
        context: dict,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """Gera uma resposta em linguagem natural para o input do usuário."""
        return self._get_client().generate_llm_response(user_input, context, history=history)

    async def generate_llm_response_with_tools(
        self,
        user_input: str,
        *,
        execute_tool: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
        skip_second_llm: Callable[[dict[str, Any]], bool] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> tuple[str | None, dict[str, Any]]:
        """Primeira etapa com function calling (Gemini); monta a resposta final com o JSON da tool."""
        return await self._get_client().generate_with_tool_calling(
            user_input,
            execute_tool=execute_tool,
            skip_second_llm=skip_second_llm,
            history=history,
        )
