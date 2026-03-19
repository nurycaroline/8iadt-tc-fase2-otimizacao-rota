from .client import GeminiClient


class LLMService:
    """Fachada simples para uso de LLM no sistema."""

    def __init__(self) -> None:
        self._client: GeminiClient | None = None

    def _get_client(self) -> GeminiClient:
        if self._client is None:
            self._client = GeminiClient()
        return self._client

    def generate_llm_response(self, user_input: str, context: dict) -> str:
        """Gera uma resposta em linguagem natural para o input do usuário."""
        return self._get_client().generate_llm_response(user_input, context)
