# Comandos do Chat — Assistente Logístico

## Relatórios

| Frase | O que faz |
|-------|-----------|
| "relatório de hoje" | Relatório diário |
| "relatório da semana" | Relatório semanal |
| "relatório de todas as entregas" | Listagem completa |
| "relatório de entregas registradas" | Listagem completa |
| "relatório completo" | Listagem ampla |

## Minhas Rotas

| Frase | O que faz |
|-------|-----------|
| "qual a minha rota de hoje" | Rotas do dia (pede veículo) |
| "minhas rotas de amanhã" | Rotas de amanhã |
| "minha rota da semana" | Rotas da semana |
| "meu roteiro" | Roteiro mais recente |
| "minha roteirização" | Igual a "minha rota" |
| "qual a rota do veículo GHI-9012" | Rota do dia |

## Períodos

Combinam com qualquer pedido de rota ou relatório.

| Palavra-chave | Período |
|---------------|---------|
| "hoje" | Dia atual |
| "amanhã" | Dia seguinte |
| "ontem" | Dia anterior |
| "essa semana" / "semana corrente" | Seg–Dom atual |
| "semana passada" | Seg–Dom anterior |
| "semana que vem" / "próxima semana" | Seg–Dom seguinte |
| "mês que vem" / "próximo mês" | Mês calendário seguinte |
| "ano que vem" / "próximo ano" | Ano calendário seguinte |
| "últimos 7 dias" / "a partir de hoje" | Últimos 7 dias |
| Datas explícitas: `22/04`, `22/04/2026`, `2026-04-22` | Dia específico |

## Estatísticas

| Frase | O que faz |
|-------|-----------|
| "quantas entregas essa semana?" | Contagem de entregas |
| "medicamento mais entregue" | Ranking de medicamentos |
| "entregas de alta prioridade" | Filtro por prioridade |

## Instruções de Motorista / Ordens de Parada

| Frase | O que faz |
|-------|-----------|
| "instruções da entrega #5" | Manual da roteirização #5 específica |
| "instruções para o motorista" | Manual completo (última roteirização, todos os veículos) |
| "manual do motorista" | Manual completo (última roteirização, todos os veículos) |
| "minhas paradas" | Paradas filtradas por veículo (pede placa/ID) |
| "minhas paradas de amanhã" | Paradas do veículo na data indicada |
| "ordens de parada" | Paradas da roteirização do período (hoje por padrão) |
| "listar paradas de amanhã" | Paradas da roteirização programada para amanhã |
| "sequência de paradas" | Paradas em ordem de entrega (período atual) |

## Sugestões de Melhoria

| Frase | O que faz |
|-------|-----------|
| "sugestões de melhoria" | Análise com base nas métricas da semana |

## Redireciona para a Interface Gráfica

Essas frases **não executam no chat** — orientam o usuário a usar a UI.

| Frase | Resultado |
|-------|-----------|
| "otimizar rotas" / "gerar rota" / "criar rotas" | Instruções para usar a interface gráfica |
| "rodar algoritmo" / "algoritmo genético" / "ga" | Idem |

## Follow-ups

Quando o assistente faz uma pergunta, responda diretamente:

- **Veículo**: placa (`ABC-1234`) ou ID (`3` ou `veículo 3`)
- **Data**: formato brasileiro (`22/04`) ou ISO (`2026-04-22`)
