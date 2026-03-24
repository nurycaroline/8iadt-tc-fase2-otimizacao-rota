"""Declarações de tools (function calling) para o Gemini."""

from google.generativeai.types import FunctionDeclaration, Tool

# JSON Schema (OpenAPI subset) aceito pelo google-generativeai.
CONSULTAR_BASE_LOGISTICA_DECL = FunctionDeclaration(
    name="consultar_base_logistica",
    description=(
        "Consulta dados reais do sistema de roteirização hospitalar (roteirizações, rotas, paradas, veículos). "
        "Chame esta função sempre que precisar de informações sobre rotas, entregas, relatórios ou métricas. "
        "A data operacional das rotas é `data_programada` (não confundir com created_at). "
        "Não existe cadastro de motorista/pessoa: referências a 'eu', 'minhas', 'motorista' devem ser resolvidas "
        "com veiculo_id ou placa do veículo."
    ),
    parameters={
        "type": "object",
        "properties": {
            "intent": {
                "type": "string",
                "enum": [
                    "rotas_todas",
                    "rotas_minhas",
                    "rotas_veiculo",
                    "programacao_entregas",
                    "estatisticas",
                    "relatorio",
                    "instrucoes_motorista",
                    "resumo_roteirizacao",
                    "sugestoes_melhoria",
                    "lista_medicamentos",
                ],
                "description": (
                    "rotas_todas: rotas programadas de todos os veículos; "
                    "rotas_minhas: rotas do veículo do usuário (exige veiculo_id ou placa); "
                    "rotas_veiculo: rotas de um veículo específico (exige veiculo_id ou placa); "
                    "programacao_entregas: mesma base de rotas/paradas no período; "
                    "lista_medicamentos: medicamentos cadastrados (insumos); por padrão só nomes; "
                    "use lista_medicamentos_campos se o usuário pedir peso, volume e/ou prioridade; "
                    "estatisticas: contagens, medicamentos, prioridades; "
                    "relatorio: relatórios com métricas (diário/semanal/agregados) sobre dados já salvos — não é criar rota na UI; "
                    "instrucoes_motorista: instruções de rota (usa roteirizacao_id se informado, senão última); "
                    "resumo_roteirizacao: resumo de uma roteirização (roteirizacao_id) ou última disponível; "
                    "sugestoes_melhoria: dados para sugerir melhorias nas rotas."
                ),
            },
            "periodo": {
                "type": "string",
                "enum": [
                    "hoje",
                    "amanha",
                    "ontem",
                    "semana_que_vem",
                    "semana_passada",
                    "semana_corrente",
                    "ultimos_7_dias",
                    "mes_que_vem",
                    "ano_que_vem",
                    "ano_corrente",
                    "ultimos_12_meses",
                ],
                "description": (
                    "Janela de tempo no horário de Brasília (filtro por data_programada). "
                    "Use 'hoje' se o usuário não especificar. "
                    "ano_corrente = 1/jan a 31/dez do ano atual; ultimos_12_meses = janela móvel de ~12 meses."
                ),
            },
            "data_referencia": {
                "type": "string",
                "description": (
                    "Data única quando o usuário pedir um dia específico (YYYY-MM-DD ou DD/MM ou DD/MM/AAAA). "
                    "Tem prioridade sobre `periodo` quando preenchida."
                ),
            },
            "veiculo_id": {
                "type": "integer",
                "description": "ID do veículo cadastrado (filtro para minhas rotas ou rota do veículo).",
            },
            "placa": {
                "type": "string",
                "description": "Placa do veículo (ex.: ABC-1234), alternativa ao veiculo_id.",
            },
            "roteirizacao_id": {
                "type": "integer",
                "description": "ID da roteirização (entrega otimizada) quando o usuário citar entrega #N.",
            },
            "metrica": {
                "type": "string",
                "enum": [
                    "resumo",
                    "contagem_paradas",
                    "medicamento_mais_entregue",
                    "alta_prioridade",
                    "ultima_entrega_prioritaria",
                    "ultima_entrega",
                ],
                "description": "Usado quando intent=estatisticas.",
            },
            "relatorio_tipo": {
                "type": "string",
                "enum": [
                    "diario_semanal_combinado",
                    "diario",
                    "semanal",
                    "por_veiculo",
                    "por_medicamento",
                    "por_prioridade",
                    "por_endereco",
                    "otimizacao_diaria",
                    "otimizacao_semanal",
                ],
                "description": "Usado quando intent=relatorio.",
            },
            "lista_medicamentos_campos": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": ["peso", "volume", "prioridade"],
                },
                "description": (
                    "Quando intent=lista_medicamentos: colunas extras além do nome. "
                    "Inclua apenas o que o usuário pediu (ex.: só ['peso'], ou ['peso','prioridade']). "
                    "Se não pedir extras, omita este campo."
                ),
            },
        },
        "required": ["intent"],
    },
)

LOGISTICA_TOOLS = Tool(function_declarations=[CONSULTAR_BASE_LOGISTICA_DECL])
