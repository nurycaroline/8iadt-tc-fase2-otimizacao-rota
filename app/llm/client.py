import json
import os
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import HTTPException  # type: ignore
import google.generativeai as genai  # type: ignore
from google.generativeai import protos  # type: ignore
from google.protobuf.json_format import MessageToDict  # type: ignore

from app.llm.gemini_tools import LOGISTICA_TOOLS

CONTEXTO_SISTEMA = (
    "Você é um assistente logístico especializado em distribuição hospitalar. "
    "Sua tarefa é responder perguntas e gerar relatórios com base nas instruções enviadas. "
    "Suas respostas devem ser claras, objetivas e em português brasileiro. "
    "Medicamentos podem ter prioridades diferentes e o sistema pode operar com um ou múltiplos veículos. "
    "Não existe cadastro de motorista ou pessoa: quando o usuário disser 'eu', 'minhas', 'motorista' ou equivalente, "
    "os dados são sempre filtrados por veículo (veiculo_id ou placa). "
    "Em consultas de rotas por data programada, não mencione nem interprete status de roteirização (pendente, concluída, etc.): "
    "isso não descreve se ainda há entrega a cumprir no dia; use apenas data programada, veículo e paradas."
)

INSTRUCOES = (
    "1. Para relatórios diários/semanais: organize em três seções obrigatórias:\n"
    "   - **Eficiência**: quantidade de rotas/entregas, distância total e média percorrida, quantidade de paradas.\n"
    "   - **Economia**: veículos utilizados, distância por veículo, aproveitamento de recursos.\n"
    "   - **Otimização**: fitness de distância (menor = melhor rota), fitness de prioridade "
    "(menor = melhor atendimento de prioridades), algoritmo utilizado, objetivo da solução.\n"
    "   Use apenas dados presentes no JSON. Cada seção deve ter uma tabela Markdown.\n"
    "2. Para motoristas: gere instruções claras e detalhadas das rotas.\n"
    "3. Para perguntas gerais: use linguagem natural e seja direto.\n"
    "4. Sugira melhorias no processo se identificar padrões de atraso ou ineficiência."
)

FORMATO_RESPOSTA = (
    "REGRAS DE FORMATAÇÃO (obrigatórias):\n"
    "- Use Markdown para formatar a resposta.\n"
    "- Sempre que apresentar dados estruturados (rotas, entregas, métricas, resumos), use **tabelas Markdown**.\n"
    "  Exemplo de tabela:\n"
    "  | Campo | Valor |\n"
    "  |-------|-------|\n"
    "  | Período | Hoje — 21/03 |\n"
    "  | Entregas | 3 encontrada(s) |\n\n"
    "- Para listas de paradas/entregas com múltiplos campos, use tabela com colunas (Ordem, Medicamento, Prioridade, etc.).\n"
    "- Separe seções com títulos usando ### ou **negrito**.\n"
    "- Adicione quebras de linha entre seções para facilitar a leitura.\n"
    "- NÃO junte informações em uma única linha separadas por ponto-e-vírgula. Cada informação deve ser uma linha ou célula de tabela.\n"
    "- Uma tabela principal de dados por resposta; não repita o mesmo período em parágrafo longo e de novo no rodapé.\n"
    "- Para motoristas: frases curtas; para relatórios de gestor: seções com métricas, sem enrolação.\n"
    "- Em relatórios (relatorio, sugestoes_melhoria, estatisticas): use apenas números e campos presentes no JSON; não invente métricas.\n\n"
    "Se a resposta já incluir um título claro e uma tabela principal com os dados, pode omitir a tabela de rodapé de contexto.\n"
    "Caso contrário, termine com uma tabela de contexto curta:\n\n"
    "| Info | Detalhe |\n"
    "|------|--------|\n"
    "| Período | <DD/MM ou faixa de datas> |\n"
    "| Base usada | <entregas, IDs, intervalo> |\n\n"
    "Use os campos `periodo_considerado` e `base_usada` presentes no JSON de `DADOS DISPONÍVEIS NO SISTEMA` para preencher essa tabela.\n"
    "Se não houver dados suficientes no banco para o período solicitado, diga isso claramente."
)

SYSTEM_TOOL_ROUTER = (
    CONTEXTO_SISTEMA
    + "\n\n"
    + "Quando a pergunta depender de dados do sistema (rotas, entregas, veículos, relatórios, métricas), "
    "você DEVE chamar a função `consultar_base_logistica` com os parâmetros adequados. "
    "Não invente IDs, placas ou datas. "
    "Se faltar veículo/placa para 'minhas rotas', ainda assim chame a função — o sistema orientará o usuário.\n\n"
    + "Dados temporais: o sistema filtra rotas por **data_programada** (dia operacional programado), não por created_at. "
    "Se o usuário disser uma data específica (ex.: 22/04/2026), preencha `data_referencia` (e pode combinar com periodo=hoje ignorado). "
    "Para visão anual use periodo=ano_corrente ou ultimos_12_meses quando fizer sentido.\n"
    + "Pedidos de **relatório**, **listagem** ou **entregas registradas** no banco: use `intent=relatorio` ou `programacao_entregas` com `consultar_base_logistica`. "
    "Isso NÃO é pedido para criar/otimizar rotas na interface gráfica.\n\n"
    + "Pedido de **lista de medicamentos** (cadastro): use `intent=lista_medicamentos`; "
    "só nomes por padrão; preencha `lista_medicamentos_campos` com peso/volume/prioridade se o usuário pedir. "
    "Não use rotas nem programacao_entregas para isso.\n\n"
    + "Regras importantes:\n"
    + "- Frases como 'qual a minha rota de hoje', 'minhas rotas amanhã', 'minha rota' são consulta de ROTAS (intent=rotas_minhas), "
    "NÃO são relatório. Use periodo conforme o texto (hoje, amanha, etc.). Não peça esclarecimento perguntando se o usuário quer relatório.\n"
    + "- Só use intent=relatorio se o usuário pedir explicitamente relatório, métricas agregadas ou 'relatório'.\n"
    + "- Nunca responda só com pedido de esclarecimento se puder chamar a função com uma hipótese razoável (ex.: minha rota + hoje → rotas_minhas + hoje).\n\n"
    + "FORMATAÇÃO: Quando responder diretamente (sem tool), use Markdown com tabelas para dados estruturados. "
    "Separe informações em linhas diferentes. NÃO junte tudo em uma linha só."
)


def _function_call_args_to_dict(fc: protos.FunctionCall) -> dict[str, Any]:
    if not fc.args:
        return {}
    try:
        return MessageToDict(fc.args)
    except Exception:
        return dict(fc.args.items()) if hasattr(fc.args, "items") else {}


def _response_text_or_empty(response: Any) -> str:
    try:
        t = response.text
        if t:
            return t
    except Exception:
        pass
    return ""


# Limite para não estourar contexto do modelo (mensagens user/assistant alternadas).
_MAX_HISTORY_TURNS = 30


def _trim_history(history: list[dict[str, str]] | None) -> list[dict[str, str]]:
    if not history:
        return []
    out: list[dict[str, str]] = []
    for m in history[-_MAX_HISTORY_TURNS:]:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role not in ("user", "assistant") or not content:
            continue
        out.append({"role": role, "content": content})
    return out


def _history_to_gemini_contents(history: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Mapeia user|assistant → user|model (Gemini)."""
    contents: list[dict[str, Any]] = []
    for m in history:
        gr = "user" if m["role"] == "user" else "model"
        contents.append({"role": gr, "parts": [{"text": m["content"]}]})
    return contents


def _format_history_for_prompt_block(history: list[dict[str, str]]) -> str:
    if not history:
        return ""
    lines: list[str] = []
    for m in history:
        label = "Usuário" if m["role"] == "user" else "Assistente"
        lines.append(f"{label}: {m['content']}")
    return "Histórico da conversa (mensagens anteriores):\n" + "\n".join(lines) + "\n\n---\n\n"


class GeminiClient:
    """Wrapper para comunicação com a API do Google Gemini (function calling na 1ª etapa)."""

    def __init__(self) -> None:
        api_key = os.getenv("GEMINI_API_KEY")
        model_name = os.getenv("GEMINI_MODEL")

        if not api_key or not model_name:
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
        self._model_name = model_name if "/" in model_name else f"models/{model_name}"
        # Respostas finais com JSON no prompt (sem system_instruction duplicada).
        self._model = genai.GenerativeModel(self._model_name)
        # Primeira etapa: escolha de parâmetros via tool calling.
        self._model_tools = genai.GenerativeModel(
            self._model_name,
            system_instruction=SYSTEM_TOOL_ROUTER,
        )

    def generate_llm_response(
        self,
        user_input: str,
        context: dict,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """Envia prompt à LLM com o contexto dinâmico e retorna a resposta (sem tools)."""
        try:
            hist = _trim_history(history)
            hist_block = _format_history_for_prompt_block(hist)
            context_json = json.dumps(context, ensure_ascii=False)
            prompt = (
                f"{hist_block}"
                f"{CONTEXTO_SISTEMA}\n\n"
                f"DADOS DISPONÍVEIS NO SISTEMA (JSON):\n{context_json}\n\n"
                f"INSTRUÇÕES:\n{INSTRUCOES}\n\n"
                f"{FORMATO_RESPOSTA}\n\n"
                f"Pergunta atual do usuário:\n{user_input}"
            )
            response = self._model.generate_content(prompt)
            return _response_text_or_empty(response) or "(Resposta vazia do modelo.)"
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e)) from e

    async def generate_with_tool_calling(
        self,
        user_input: str,
        execute_tool: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
        skip_second_llm: Callable[[dict[str, Any]], bool] | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> tuple[str | None, dict[str, Any]]:
        """
        1) Modelo escolhe argumentos via `consultar_base_logistica`.
        2) Executa a consulta no banco.
        3) Se `skip_second_llm` retornar True, não chama a LLM de novo (resposta direta no endpoint).
        4) Caso contrário, gera texto com `generate_llm_response` usando o JSON retornado.

        `history`: mensagens anteriores (user/assistant), sem a pergunta atual.

        Retorna (texto_ou_none, contexto_tool).
        """
        hist = _trim_history(history)
        contents: list[Any] = _history_to_gemini_contents(hist)
        contents.append({"role": "user", "parts": [{"text": user_input}]})
        try:
            response = await self._model_tools.generate_content_async(
                contents,
                tools=[LOGISTICA_TOOLS],
                tool_config={
                    "function_calling_config": {
                        "mode": "AUTO",
                    }
                },
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e)) from e

        cand = response.candidates[0].content
        parts = list(cand.parts) if cand and cand.parts else []

        function_calls: list[protos.FunctionCall] = []
        for p in parts:
            if p and getattr(p, "function_call", None):
                function_calls.append(p.function_call)

        # Sem tool: usa texto do modelo ou fallback.
        if not function_calls:
            text = _response_text_or_empty(response)
            if text:
                return text, {"tipo_resposta": "sem_tool", "texto_modelo": text}
            return (
                "Não consegui interpretar a pergunta com os dados disponíveis. "
                "Tente incluir período (hoje, amanhã, semana) e, se for 'suas' rotas, veículo ou placa.",
                {"tipo_resposta": "sem_tool"},
            )

        merged: dict[str, Any] = {}
        for fc in function_calls:
            if fc.name != "consultar_base_logistica":
                continue
            args = _function_call_args_to_dict(fc)
            ctx = await execute_tool(args)
            merged.update(ctx)

        if not merged:
            merged = {"tipo_resposta": "erro_tool", "observacoes": "Nenhum resultado da ferramenta."}

        if skip_second_llm is not None and skip_second_llm(merged):
            return None, merged

        # Resposta formatada no backend (chat.py); evita texto longo da 2ª chamada à LLM.
        if merged.get("exibicao_simplificada", {}).get("texto_formatado"):
            return None, merged

        text = self.generate_llm_response(user_input, merged, history=hist)
        return text, merged
