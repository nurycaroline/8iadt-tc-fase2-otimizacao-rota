import os
import json
from fastapi import HTTPException  # type: ignore
import google.generativeai as genai  # type: ignore


CONTEXTO_SISTEMA = (
    "Você é um assistente logístico especializado em distribuição hospitalar. "
    "Sua tarefa é responder perguntas e gerar relatórios com base nas instruções enviadas. "
    "Suas respostas devem ser claras, "
    "objetivas e em português brasileiro. Considere sempre a criticidade "
    "Medicamentos podem ter prioridades diferentes) e "
    "o sistema pode operar com um ou múltiplos veículos simultâneos."
)

INSTRUCOES = (
    "1. Para relatórios diários/semanais: Foque em eficiência, economia de tempo e recursos. "
    "2. Para motoristas: Gere instruções claras e detalhadas das rotas. "
    "3. Para perguntas gerais: Use linguagem natural e seja direto. "  
    "4. Sugira melhorias no processo se identificar padrões de atraso ou ineficiência."
)

FORMATO_RESPOSTA = (
    "A resposta deve SEMPRE terminar com estas seções (mesmo em respostas genéricas):\n"
    "1) Período considerado: <texto com de DD/MM a DD/MM ou uma frase equivalente>\n"
    "2) Base usada: <o que você usou do banco/entregas/rotas; inclua IDs e/ou o intervalo de datas>\n"
    "Use os campos `periodo_considerado` e `base_usada` presentes no JSON de `DADOS DISPONÍVEIS NO SISTEMA` para preencher essas seções.\n"
    "Se não houver dados suficientes no banco para o período solicitado, diga isso claramente na seção 'Base usada'."
)


class GeminiClient:
    """Wrapper para comunicação com a API do Google Gemini."""

    def __init__(self) -> None:
        api_key = os.getenv("GEMINI_API_KEY")
        model_name = os.getenv("GEMINI_MODEL")

        if not api_key or not model_name:
            # Se faltar configuração, devolve instruções claras no endpoint /chat.
            # Isso será exibido na UI do chat.
            lines: list[str] = []
            if not api_key:
                lines.append(
                    "Uma chave de API da LLM não foi configurada. Certifique-se de que a variável de ambiente GEMINI_API_KEY está definida."
                )
            if not model_name:
                lines.append(
                    "O modelo da LLM não foi configurado. Certifique-se de que a variável de ambiente GEMINI_MODEL está definida."
                )

            detail = "\n\n".join(lines) if lines else "LLM não configurado."
            raise HTTPException(status_code=500, detail=detail)

        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model_name)

    def generate_llm_response(self, user_input: str, context: dict) -> str:
        """Envia prompt à LLM com o contexto dinâmico e retorna a resposta."""
        try:
            context_json = json.dumps(context, ensure_ascii=False)
            prompt = (
                f"{CONTEXTO_SISTEMA}\n\n"
                f"DADOS DISPONÍVEIS NO SISTEMA (JSON):\n{context_json}\n\n"
                f"INSTRUÇÕES:\n{INSTRUCOES}\n\n"
                f"{FORMATO_RESPOSTA}\n\n"
                f"Pergunta do usuário:\n{user_input}"
            )
            response = self._model.generate_content(prompt)
            return response.text
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
