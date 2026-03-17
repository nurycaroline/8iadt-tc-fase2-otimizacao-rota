# Copilot Instructions — Otimização de Rota

## Visão do Projeto

Sistema de otimização de rotas para distribuição de medicamentos utilizando algoritmo genético (Travelling Salesman Problem — TSP). O projeto é composto por um núcleo de algoritmo de otimização, uma API REST e uma interface web em Streamlit.

## Arquitetura

Projeto Python único com pacote principal `app/`:

- **`app/ga/`** — Algoritmo genético (GA). Resolve o TSP para encontrar a rota mais curta entre pontos de entrega.
- **`app/api/`** — API REST com FastAPI. Define rotas, schemas e dependências.
- **`app/db/`** — Camada de persistência com SQLAlchemy 2.0 (async) + SQLite, modelos e repositórios.
- **`app/ui/`** — Interface web com Streamlit multipage (`Home.py`, `pages/`, `components/`).
- **`scripts/`** — Scripts utilitários (`dev.py`, `seed_data.py`, `pygame_visualizer.py`).
- **`data/`** — Arquivos de dados (`data.csv`).

## Code Style

- Python 3.14+
- Type hints em todas as funções
- Docstrings em português para camadas de API, serviços e UI
- Nomes de variáveis e funções em inglês
- Termos de domínio em português: remédio, insumo, prioridade, dias_para_entrega
- Usar `Mapped` e `mapped_column` do SQLAlchemy (estilo moderno)
- Pydantic v2 com `model_config` ao invés de `class Config`

## Dados

Conjunto de pontos de entrega de medicamentos com os seguintes campos:
- `latitude` (float) — coordenada geográfica
- `longitude` (float) — coordenada geográfica
- `remedio` (str) — nome do medicamento
- `dias_para_entrega` (int) — prazo de entrega
- `prioridade` (int) — nível de prioridade (1 = alta, 2 = média, 3 = baixa)

O arquivo de dados fica em `data/data.csv`. Na primeira inicialização, o banco é populado automaticamente a partir desse CSV; também há o script `scripts/seed_data.py` para popular manualmente.

## Python / ambiente virtual

Antes de rodar qualquer comando `python`, `pip` ou `pytest`: ativar o venv do projeto. Pastas típicas: `.venv` ou `ambiente_virtual`. Ex.: `source .venv/bin/activate && python scripts/dev.py`. Se nenhuma existir: tentar descobrir o venv (ex.: outros nomes comuns ou diretórios com `pyvenv.cfg`). Se não encontrar ou encontrar mais de um, perguntar ao usuário.

## Build & Run

```bash
# Executar tudo com Docker
docker compose up --build

# API:      http://localhost:8000
# Swagger:  http://localhost:8000/docs
# UI:       http://localhost:8501
```

### Execução local (sem Docker)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=.

cp .env.example .env

# API + UI juntos
python scripts/dev.py
```

API em `http://localhost:8000` e UI em `http://localhost:8501`.

## Algoritmo Genético

- **Seleção**: por fitness (distância total do percurso — menor é melhor)
- **Crossover**: Order Crossover (OX)
- **Mutação**: swap de cidades adjacentes com probabilidade configurável
- **Elitismo**: melhores indivíduos passam direto para próxima geração
- Funções principais em `app/ga/genetic_algorithm.py` e módulos relacionados (`distance_matrix.py`, etc.): `generate_random_population`, `calculate_fitness`, `order_crossover`, `mutate`, `sort_population`
