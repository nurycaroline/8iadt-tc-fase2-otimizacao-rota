# Tech Challenge - Fase 2 - Otimizacao de Rotas (Grupo 12)

Sistema de otimizacao de rotas para distribuicao de medicamentos e insumos hospitalares com foco em mTSP/VRP, usando NSGA-II e TPS.

- Relatorio tecnico detalhado no repo: [relatorio-tecnico.md](relatorio-tecnico.md)
- Relatorio tecnico (Google Docs): https://docs.google.com/document/d/10xGsopD-duku54v-r-atPv30Px79sDMGQCylZRqrluc
- Video de apresentacao: https://youtu.be/VVJREQqpNKw

## Visao geral

A aplicacao combina:

- API REST (FastAPI) para operacao e consulta de dados logistico-operacionais
- Motor de otimizacao com NSGA-II (multiobjetivo) e TPS (restricoes reais)
- Interface Streamlit para criar roteirizacoes, analisar rotas e consultar o chat
- Integracao com Gemini para consultas em linguagem natural sobre dados de rota

## Principais funcionalidades

- Otimizacao multi-veiculo com restricoes de peso e volume
- Balanceamento entre distancia total e prioridade de entrega
- Persistencia completa de roteirizacao, solucoes, roteiros e paradas
- Chat para perguntas sobre rotas, veiculos e entregas
- Visualizadores graficos para analise de convergencia

## Demonstracao visual

### Criar roteirizacao

![Tela de criacao de roteirizacao](.github/imagens/criar-roterizacao.png)

### Rotas otimizadas

![Tela com mapa e metricas das rotas](.github/imagens/rota-otimizada.png)

### Rotas otimizadas (visao TPS)

![Tela com foco em solucao TPS](.github/imagens/rota-otimizada-tsp.png)

### Chat inteligente

![Tela de consulta via chat](.github/imagens/chat.png)

## Arquitetura resumida

```text
app/
  api/        # FastAPI (rotas, schemas, dependencies)
  services/   # orquestracao dos fluxos de negocio
  ga/         # NSGA-II, TPS, operadores e fitness
  db/         # modelos, repositorios e sessao SQLAlchemy async
  llm/        # integracao com Gemini
  ui/         # Streamlit (Home + pages + components)
```

## Tecnologias

- Python 3.14
- FastAPI
- Streamlit
- SQLAlchemy 2.0 (async) + SQLite
- Pydantic v2
- Pygame (visualizadores)

## Requisitos

- Docker e Docker Compose (recomendado)
- Ou Python 3.14 + ambiente virtual

## Como executar com Docker

```bash
cp .env.example .env
docker compose up --build
```

Acessos:

- API: http://localhost:8000
- Swagger: http://localhost:8000/docs
- UI: http://localhost:8501

## Como executar localmente

```bash
python -m venv .venv
source .venv/bin/activate          # Linux/macOS
# .venv\\Scripts\\Activate.ps1     # Windows PowerShell

pip install -e ".[gui,dev]"
cp .env.example .env
python scripts/dev.py
```

Acessos:

- API: http://localhost:8000
- UI: http://localhost:8501

## Configuracao do chat (Gemini)

Para habilitar o endpoint de chat, configure `GEMINI_API_KEY` no arquivo `.env`.

## Testes

```bash
source .venv/bin/activate
pytest -q
```

## Endpoints principais

Swagger completo em http://localhost:8000/docs.

| Recurso | Endpoint base | Operacoes |
|---|---|---|
| Insumos | `/insumos` | listar, detalhe, criar, atualizar, remover |
| Veiculos | `/veiculos` | listar, detalhe, criar, atualizar, remover |
| Roteirizacoes | `/roteirizacoes` | listar, detalhe, otimizar, remover |
| Chat | `/chat` | status e consulta em linguagem natural |

## O que esta detalhado no relatorio tecnico

Este README ficou intencionalmente mais objetivo. Os detalhes abaixo estao no relatorio:

- Formulacao matematica de fitness e penalidades
- Justificativa dos operadores geneticos (selecao, crossover, mutacao)
- Estrategia Giant-Tour com delimitadores e fluxo TPS
- Parametros e comportamento do NSGA-II
- Benchmark comparativo NSGA-II vs TPS (metodologia e resultados)
- Diagramas de arquitetura, modelo de dados e sequencia

Leia em: [relatorio-tecnico.md](relatorio-tecnico.md)

## Benchmark e visualizadores

- Benchmark: [scripts/benchmark.py](scripts/benchmark.py)
- Visualizador NSGA-II: [scripts/nsga2_visualizer.py](scripts/nsga2_visualizer.py)
- Visualizador TPS: [scripts/tps_multi_visualizer.py](scripts/tps_multi_visualizer.py)
- Visualizador GA legado: [scripts/pygame_visualizer.py](scripts/pygame_visualizer.py)

## Estrutura do projeto (resumo)

```text
app/
data/
scripts/
tests/
notebooks/
```

## Time - Grupo 12

- Ana Paula Rodrigues Pereira (RM 369663)
- Debora Priscila de Oliveira (RM 370133)
- Leander Seefeld (RM 370115)
- Nurielly Caroline Brizola (RM 370109)
