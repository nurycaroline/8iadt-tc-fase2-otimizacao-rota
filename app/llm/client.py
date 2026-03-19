import os
from fastapi import HTTPException
import google.generativeai as genai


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

CURRENT_DATA = {
    "data_hoje": "2026-03-12",
    "total_entregas": 15,
    "entregas_prioritarias": 3,
    "medicamento_mais_comum": "Insulina",
    "ultima_entrega_prioritaria": {"endereco": "Rua X, 123", "medicamento": "Adrenalina"},
    "rotas_otimizadas": [
        {"veiculo": 1, "paradas": ["Hosp. Central", "UBS Norte", "Rua X, 123"], "distancia": "45km"}
    ],
    "economias": "Redução de 20% no tempo comparado à rota manual"
}

PROMPT = f"""
{CONTEXTO_SISTEMA}

DADOS ATUAIS:
{CURRENT_DATA}

INSTRUÇÕES:
{INSTRUCOES}
"""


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

    def generate_llm_response(self, user_input: str) -> str:
        """Envia prompt à LLM com o contexto do sistema e retorna a resposta."""
        try:
            response = self._model.generate_content(f"{PROMPT}\n\nUsuário: {user_input}")
            return response.text
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
