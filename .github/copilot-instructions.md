# Copilot Instructions — Otimização de Rota

## Visão do Projeto

Sistema de otimização de rotas para distribuição de medicamentos em São Paulo utilizando algoritmo genético (Travelling Salesman Problem — TSP). O projeto é composto por um algoritmo de otimização, uma API REST e uma interface web.

## Arquitetura

Monorepo com 3 módulos:

- **`algoritmo/`** — Algoritmo genético (GA) + visualização com Pygame. Resolve o TSP para encontrar a rota mais curta entre pontos de entrega.
- **`backend/`** — API REST com FastAPI + SQLAlchemy + SQLite (async via aiosqlite). CRUD de insumos (medicamentos para entrega). Swagger automático em `/docs`.
- **`frontend/`** — Interface web com Streamlit multipage. 3 telas: Otimização de Rota, Cadastro de Insumos, Chat.

## Code Style

- Python 3.14+
- Type hints em todas as funções
- Docstrings em português
- Nomes de variáveis e funções em inglês
- Termos de domínio em português: remédio, insumo, prioridade, dias_para_entrega
- Usar `Mapped` e `mapped_column` do SQLAlchemy (estilo moderno)
- Pydantic v2 com `model_config` ao invés de `class Config`

## Dados

60 pontos de entrega de medicamentos em São Paulo com os seguintes campos:
- `latitude` (float) — coordenada geográfica
- `longitude` (float) — coordenada geográfica
- `remedio` (str) — nome do medicamento
- `dias_para_entrega` (int) — prazo de entrega
- `prioridade` (int) — nível de prioridade (1 = alta, 2 = média, 3 = baixa)

Os dados estão em `backend/data/data.csv` e são carregados via seed na inicialização do backend.

## Build & Run

```bash
# Executar tudo com Docker
docker compose up --build

# Backend: http://localhost:8000
# Swagger: http://localhost:8000/docs
# Frontend: http://localhost:8501
```

### Execução local (sem Docker)

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Frontend
cd frontend
pip install -r requirements.txt
streamlit run app.py --server.port=8501
```

## Algoritmo Genético

- **Seleção**: por fitness (distância total do percurso — menor é melhor)
- **Crossover**: Order Crossover (OX)
- **Mutação**: swap de cidades adjacentes com probabilidade configurável
- **Elitismo**: melhores indivíduos passam direto para próxima geração
- Funções principais em `algoritmo/genetic_algorithm.py`: `generate_random_population`, `calculate_fitness`, `order_crossover`, `mutate`, `sort_population`
