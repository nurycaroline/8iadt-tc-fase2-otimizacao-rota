# Plan: Backend FastAPI + Frontend Streamlit + Docker

## TL;DR
Criar um backend FastAPI com CRUD de insumos (seed via data.csv), frontend Streamlit com 3 telas (principal placeholder, cadastro de insumos, chat placeholder), Docker Compose para orquestrar tudo, e README atualizado com instruções de execução.

---

## Fase 1: Backend FastAPI

### Step 1 — Estrutura do backend
- Criar pasta `backend/` na raiz do projeto
- Criar `backend/requirements.txt` com: `fastapi`, `uvicorn[standard]`, `sqlalchemy`, `aiosqlite` (SQLite async para simplificar — sem necessidade de container DB separado)
- Criar `backend/app/__init__.py`

### Step 2 — Modelo de dados (SQLAlchemy)
- Criar `backend/app/database.py` — configuração do SQLAlchemy com SQLite (`insumos.db`)
- Criar `backend/app/models.py` — model `Insumo` com campos:
  - `id: int` (PK, autoincrement)
  - `latitude: float`
  - `longitude: float`
  - `remedio: str`
  - `dias_para_entrega: int`
  - `prioridade: int`

### Step 3 — Schemas Pydantic
- Criar `backend/app/schemas.py` com:
  - `InsumoBase` (campos compartilhados)
  - `InsumoCreate` (para criação)
  - `InsumoResponse` (com id, herda de InsumoBase, model_config com from_attributes=True)

### Step 4 — CRUD e Rotas
- Criar `backend/app/crud.py` — funções CRUD: `get_insumos`, `get_insumo`, `create_insumo`, `update_insumo`, `delete_insumo`
- Criar `backend/app/routes.py` — APIRouter com endpoints:
  - `GET /insumos` — listar todos
  - `GET /insumos/{id}` — buscar por id
  - `POST /insumos` — criar novo
  - `PUT /insumos/{id}` — atualizar
  - `DELETE /insumos/{id}` — deletar

### Step 5 — Seed e Main
- Criar `backend/app/seed.py` — ler `algoritmo/data/data.csv` e popular tabela Insumo se vazia
  - O CSV será copiado para `backend/data/data.csv` no Docker build
- Criar `backend/app/main.py`:
  - FastAPI app com título e descrição (Swagger automático em `/docs`)
  - Evento de startup: criar tabelas + executar seed
  - Incluir router de insumos
  - CORS middleware habilitado (para Streamlit acessar)

---

## Fase 2: Frontend Streamlit

### Step 6 — Estrutura do frontend
- Criar pasta `frontend/`
- Criar `frontend/requirements.txt` com: `streamlit`, `requests`, `pandas`

### Step 7 — App principal com navegação
- Criar `frontend/app.py` — página principal com sidebar de navegação (st.navigation ou st.page_link)
- 3 páginas:
  1. **Otimização de Rota** (página principal) — placeholder com st.info("Implementação futura")
  2. **Insumos** — CRUD completo
  3. **Chat** — placeholder com exemplo básico

### Step 8 — Página de Insumos
- Criar `frontend/pages/insumos.py`:
  - Listar insumos em tabela (st.dataframe) via GET /insumos
  - Formulário de cadastro (st.form) com campos: remedio, latitude, longitude, dias_para_entrega, prioridade
  - Botão de deletar por linha
  - Comunicação com backend via `requests` usando variável de ambiente `BACKEND_URL`

### Step 9 — Página de Chat (placeholder)
- Criar `frontend/pages/chat.py`:
  - Exemplo básico com st.chat_input e st.chat_message
  - Mensagem fixa de boas-vindas
  - st.info("Implementação futura — integração com LLM")

### Step 10 — Página principal (placeholder)
- Criar `frontend/pages/rota.py`:
  - Placeholder com st.info("Implementação futura — visualização do algoritmo genético")
  - Pode mostrar st.map com coordenadas dos insumos como preview

---

## Fase 3: Docker

### Step 11 — Dockerfile do backend
- Criar `backend/Dockerfile`:
  - Base: python:3.12-slim
  - Copiar requirements e instalar
  - Copiar app/ e data/
  - CMD: uvicorn app.main:app --host 0.0.0.0 --port 8000

### Step 12 — Dockerfile do frontend
- Criar `frontend/Dockerfile`:
  - Base: python:3.12-slim
  - Copiar requirements e instalar
  - Copiar app.py e pages/
  - CMD: streamlit run app.py --server.port=8501 --server.address=0.0.0.0

### Step 13 — Docker Compose
- Criar `docker-compose.yml` na raiz:
  - Serviço `backend`: build backend/, porta 8000:8000, volume para data.csv
  - Serviço `frontend`: build frontend/, porta 8501:8501, env BACKEND_URL=http://backend:8000, depends_on backend

---

## Fase 4: Documentação

### Step 14 — Atualizar README.md
- Seção "Como executar com Docker" (docker compose up --build)
- Seção "Como executar localmente" (backend e frontend separadamente)
- Seção "Endpoints da API" com link para Swagger (/docs)
- Seção "Estrutura do projeto" atualizada
- Manter seção original do algoritmo Pygame

---

## Fase 5: Copilot Instructions

### Step 15 — Criar `.github/copilot-instructions.md`
- Criar pasta `.github/` na raiz do projeto
- Criar `.github/copilot-instructions.md` com instruções workspace-wide cobrindo:
  - **Visão do Projeto**: sistema de otimização de rotas para distribuição de medicamentos em São Paulo usando algoritmo genético (TSP)
  - **Arquitetura**: monorepo com 3 módulos — `algoritmo/` (GA+Pygame), `backend/` (FastAPI+SQLite), `frontend/` (Streamlit)
  - **Code Style**: Python 3.12+, type hints, docstrings em português, nomes de variáveis em inglês mas domínio em português (remédio, insumo, prioridade)
  - **Backend Conventions**: FastAPI com SQLAlchemy, Pydantic schemas, SQLite, seed de dados via CSV, Swagger em /docs
  - **Frontend Conventions**: Streamlit multipage (st.Page + st.navigation), comunicação com backend via requests, variável BACKEND_URL
  - **Build & Run**: `docker compose up --build` para tudo; backend na porta 8000, frontend na 8501
  - **Dados**: 60 pontos de entrega de medicamentos com latitude, longitude, remédio, dias_para_entrega, prioridade (1-3)
  - **Algoritmo Genético**: seleção por fitness, crossover OX, mutação swap, elitismo

### Step 16 — Criar `.github/instructions/backend.instructions.md`
- Frontmatter: `applyTo: "backend/**"`
- Instruções específicas do backend:
  - Usar SQLAlchemy com sessions via Depends
  - Schemas Pydantic v2 (model_config com from_attributes)
  - Rotas em APIRouter separado
  - Tratamento de erros com HTTPException
  - CORS habilitado

### Step 17 — Criar `.github/instructions/frontend.instructions.md`
- Frontmatter: `applyTo: "frontend/**"`
- Instruções específicas do frontend:
  - Streamlit multipage com st.Page/st.navigation
  - Usar st.cache_data para chamadas à API
  - BACKEND_URL via os.environ com fallback para localhost
  - Interface em português

### Step 18 — Criar `.github/instructions/algoritmo.instructions.md`
- Frontmatter: `applyTo: "algoritmo/**"`
- Instruções específicas do algoritmo:
  - Funções do GA em genetic_algorithm.py (generate_random_population, calculate_fitness, order_crossover, mutate, sort_population)
  - Visualização via Pygame em draw_functions.py
  - Dados de coordenadas de São Paulo
  - NumPy para cálculos numéricos

---

## Arquivos a criar/modificar

**Criar:**
- `backend/Dockerfile`
- `backend/requirements.txt`
- `backend/app/__init__.py`
- `backend/app/main.py` — FastAPI app com CORS, startup seed, include router
- `backend/app/database.py` — SQLAlchemy engine + SessionLocal + Base
- `backend/app/models.py` — model Insumo (id, latitude, longitude, remedio, dias_para_entrega, prioridade)
- `backend/app/schemas.py` — Pydantic schemas InsumoBase, InsumoCreate, InsumoResponse
- `backend/app/crud.py` — funções CRUD com Session dependency
- `backend/app/routes.py` — APIRouter com 5 endpoints REST
- `backend/app/seed.py` — ler CSV e popular DB
- `backend/data/data.csv` — cópia do algoritmo/data/data.csv
- `frontend/Dockerfile`
- `frontend/requirements.txt`
- `frontend/app.py` — entrada principal Streamlit com navegação
- `frontend/pages/rota.py` — placeholder otimização de rota
- `frontend/pages/insumos.py` — CRUD de insumos via API
- `frontend/pages/chat.py` — placeholder chat
- `docker-compose.yml`
- `.github/copilot-instructions.md` — instruções workspace-wide para Copilot
- `.github/instructions/backend.instructions.md` — instruções scoped para backend/
- `.github/instructions/frontend.instructions.md` — instruções scoped para frontend/
- `.github/instructions/algoritmo.instructions.md` — instruções scoped para algoritmo/

**Modificar:**
- `README.md` — adicionar documentação de execução com Docker e local

---

## Verificação

1. `docker compose up --build` deve subir ambos os serviços sem erros
2. Acessar http://localhost:8000/docs — Swagger funcional com todos os endpoints
3. GET http://localhost:8000/insumos — retorna 60 insumos do seed
4. POST http://localhost:8000/insumos — cria novo insumo
5. Acessar http://localhost:8501 — Streamlit carrega com 3 páginas
6. Página Insumos: tabela carrega dados, formulário cria novo insumo
7. Página Chat: exibe placeholder funcional
8. Página Rota: exibe placeholder

---

## Decisões

- **SQLite** ao invés de PostgreSQL — simplicidade, sem necessidade de container DB separado. O volume Docker persiste o arquivo .db
- **python:3.12-slim** como base — estável e compatível com todas as libs
- **Copiar data.csv** para backend/data/ ao invés de montar volume — portabilidade
- **CORS aberto para desenvolvimento** — restringir em produção
- **Streamlit multipage app** usando st.Page + st.navigation (API moderna do Streamlit)
