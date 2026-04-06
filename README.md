# Tech Challenge - Fase 2 - Otimização de Rotas (Grupo 12)

Plataforma de otimização de rotas para distribuição de medicamentos e insumos hospitalares, com foco em cenários mTSP/VRP usando NSGA-II e TPS, integrada a API REST, interface Streamlit e chat inteligente com Gemini.

- Relatório técnico completo (Google Docs): https://docs.google.com/document/d/10xGsopD-duku54v-r-atPv30Px79sDMGQCylZRqrluc
- Referência local resumida: [relatorio-tecnico.md](relatorio-tecnico.md)
- Vídeo de apresentação: https://youtu.be/VVJREQqpNKw

## Visão geral

A aplicação combina:

- API REST (FastAPI) para operação e consulta de dados logístico-operacionais
- Motor de otimização com NSGA-II (multiobjetivo) e TPS (restrições reais)
- Interface Streamlit para criar roteirizações e analisar rotas
- Chat com Gemini para consultas em linguagem natural sobre dados operacionais

![Exemplo de rotas otimizadas na interface](.github/imagens/rota-otimizada.png)

## Funcionalidades principais

- Otimização multi-veículo com restrições de peso e volume
- Balanceamento entre distância total e prioridade de entrega
- Persistência completa de roteirização, soluções, roteiros e paradas
- Chat para perguntas sobre rotas, veículos e entregas
- Visualizadores para análise de convergência

## Estrutura do repositório (resumo)

```text
app/
  api/        # FastAPI (rotas, schemas, dependencies)
  services/   # orquestração da otimização e do chat
  ga/         # NSGA-II, TPS, operadores e fitness
  db/         # modelos, repositórios e sessão SQLAlchemy async
  llm/        # integração com Gemini
  ui/         # Streamlit (Home + pages + components)
data/         # arquivos de dados para seed e cenários
scripts/      # benchmark, visualizadores e utilitários de execução
tests/        # testes unitários e de integração
notebooks/    # análises e experimentos
docs/         # diagramas de arquitetura, dados e sequência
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
# .venv\Scripts\Activate.ps1      # Windows PowerShell

pip install -e ".[gui,dev]"
cp .env.example .env
python scripts/dev.py
```

Acessos:

- API: http://localhost:8000
- UI: http://localhost:8501

## Configuração do chat (Gemini)

Para habilitar o endpoint de chat, configure `GEMINI_API_KEY` no arquivo `.env`.

## Testes

```bash
source .venv/bin/activate
pytest -q
```

## Endpoints principais

Documentação completa em: http://localhost:8000/docs.

| Recurso | Endpoint base | Operações |
|---|---|---|
| Insumos | `/insumos` | listar, detalhe, criar, atualizar, remover |
| Veículos | `/veiculos` | listar, detalhe, criar, atualizar, remover |
| Roteirizações | `/roteirizacoes` | listar, detalhe, otimizar, remover |
| Chat | `/chat` | status e consulta em linguagem natural |

## Detalhamento técnico completo

Este README foi mantido objetivo para facilitar onboarding. O detalhamento técnico completo está no Google Docs:

https://docs.google.com/document/d/10xGsopD-duku54v-r-atPv30Px79sDMGQCylZRqrluc

No material completo estão descritos:

- Formulação matemática de fitness e penalidades
- Justificativa dos operadores genéticos (seleção, crossover e mutação)
- Estratégia Giant-Tour com delimitadores e fluxo TPS
- Parâmetros e comportamento do NSGA-II
- Benchmark comparativo NSGA-II vs TPS (metodologia e resultados)
- Diagramas de arquitetura, modelo de dados e sequência

Também mantemos uma referência local em: [relatorio-tecnico.md](relatorio-tecnico.md)

## Benchmark e visualizadores

- Benchmark: [scripts/benchmark.py](scripts/benchmark.py)
- Visualizador NSGA-II: [scripts/nsga2_visualizer.py](scripts/nsga2_visualizer.py)
- Visualizador TPS: [scripts/tps_multi_visualizer.py](scripts/tps_multi_visualizer.py)
- Visualizador GA legado: [scripts/pygame_visualizer.py](scripts/pygame_visualizer.py)

## Time - Grupo 12

- [Ana Paula Rodrigues Pereira](https://github.com/AnaPRodrigues) (RM 369663)
- [Debora Priscila de Oliveira](https://github.com/deborapoh) (RM 370133)
- [Leander Seefeld](https://github.com/leanseefeld) (RM 370115)
- [Nurielly Caroline Brizola](https://github.com/nurycaroline) (RM 370109)
