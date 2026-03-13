## Plan: Reestruturação do Monorepo → Pacote Único `app/`

Migrar os 3 módulos isolados (`algoritmo/`, `backend/`, `frontend/`) para um pacote Python unificado `app/` com separação clara: `app/api`, `app/ui`, `app/ga`, `app/db`, `app/core`. Sem novos conceitos — apenas reorganização do código existente. Docker-compose mantém containers separados (API + UI), e `scripts/dev.py` roda tudo localmente.

### Estrutura Alvo

```
8iadt-tc-fase2-otimizacao-rota/
├── requirements.txt              # unificado (3 → 1)
├── README.md
├── .env.example
├── docker-compose.yml
├── Dockerfile.api
├── Dockerfile.ui
│
├── app/
│   ├── __init__.py
│   │
│   ├── api/                      # ← backend/app/
│   │   ├── __init__.py
│   │   ├── main.py               # FastAPI + lifespan + CORS + routers
│   │   ├── dependencies.py       # get_db() extraído de database.py
│   │   ├── crud.py               # ← backend/app/crud.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── supplies.py
│   │   │   ├── deliveries.py
│   │   │   ├── vehicles.py
│   │   │   └── chat.py
│   │   └── schemas/
│   │       ├── __init__.py
│   │       ├── supplies.py
│   │       ├── deliveries.py
│   │       ├── vehicles.py
│   │       └── chat.py
│   │
│   ├── ui/                       # ← frontend/
│   │   ├── Home.py               # ← frontend/app.py
│   │   └── pages/
│   │       ├── rota.py
│   │       ├── entregas.py
│   │       ├── insumos.py
│   │       └── chat.py
│   │
│   ├── ga/                       # ← algoritmo/
│   │   ├── __init__.py
│   │   ├── population.py         # generate_random_population, sort_population, get_coordinates_from_csv
│   │   ├── distance_matrix.py    # DistanceMatrix class
│   │   ├── tsp.py                # Pygame entry point
│   │   ├── draw_functions.py     # Pygame drawing
│   │   ├── operators/
│   │   │   ├── __init__.py
│   │   │   ├── selection.py      # select_parents() — extraído de tsp.py
│   │   │   ├── crossover.py      # order_crossover()
│   │   │   └── mutation.py       # mutate()
│   │   └── fitness/
│   │       ├── __init__.py
│   │       └── distance.py       # calculate_fitness, calculate_euclidean_distance
│   │
│   ├── db/                       # ← backend/app/ (database + models)
│   │   ├── __init__.py
│   │   ├── base.py               # DeclarativeBase
│   │   ├── session.py            # engine, async_session
│   │   └── models/
│   │       ├── __init__.py
│   │       ├── insumo.py         # Insumo ORM
│   │       └── veiculo.py        # Veiculo ORM
│   │
│   └── core/
│       ├── __init__.py
│       └── config.py             # DATABASE_URL, CORS_ORIGINS, BACKEND_URL, DATA_CSV_PATH
│
├── scripts/
│   ├── dev.py                    # inicia uvicorn + streamlit
│   └── seed_data.py              # ← backend/app/seed.py (inclui seed_veiculos)
│
├── data/
│   └── data.csv                  # fonte única
│
└── tests/
    └── __init__.py
```

---

### Fases

#### Fase 1 — Infraestrutura Base

1. Criar toda a árvore de diretórios e `__init__.py` vazios
2. Consolidar `data/data.csv` na raiz (remover duplicatas de `algoritmo/data/` e `backend/data/`)
3. Criar `app/core/config.py` — centralizar `DATABASE_URL`, `CORS_ORIGINS`, `BACKEND_URL`, `DATA_CSV_PATH` (hoje dispersos em 4 arquivos)
4. Criar `.env.example`
5. Mesclar 3 `requirements.txt` em 1 (deduplicar numpy, matplotlib)

#### Fase 2 — Migrar DB (*depende de Fase 1*)

6. `app/db/base.py` — extrair `Base(DeclarativeBase)` de `backend/app/database.py`
7. `app/db/session.py` — mover `engine`, `async_session`, importar `DATABASE_URL` de `app.core.config`
8. `app/db/models/insumo.py` — mover classe `Insumo`, importar `Base` de `app.db.base`
9. `app/db/models/veiculo.py` — mover classe `Veiculo`, importar `Base` de `app.db.base`
10. `app/api/dependencies.py` — extrair `get_db()` de `backend/app/database.py`

#### Fase 3 — Migrar API (*depende de Fase 2*)

11. Mover schemas (incluindo `deliveries.py` e `vehicles.py`, sem alterações de conteúdo)
12. Mover `crud.py` → `app/api/crud.py` — atualizar imports para `app.db.models.insumo`, `app.db.models.veiculo` e `app.api.schemas.*`
13. Mover routes (incluindo `deliveries.py` e `vehicles.py`) — atualizar imports para `app.api.dependencies`, `app.api.crud`, `app.api.schemas.*`
14. Criar `app/api/main.py` — reescrever `backend/app/main.py` com novos imports de `app.db`, `app.core.config`, routers
15. Mover seed → `scripts/seed_data.py` — ajustar imports, `DATA_CSV_PATH` e incluir `seed_veiculos()`

#### Fase 4 — Migrar GA (*paralela com Fase 3*)

16. `app/ga/fitness/distance.py` — extrair `calculate_euclidean_distance()` + `calculate_fitness()` de `algoritmo/genetic_algorithm.py`
17. `app/ga/operators/crossover.py` — extrair `order_crossover()`
18. `app/ga/operators/mutation.py` — extrair `mutate()`
19. `app/ga/operators/selection.py` — extrair lógica de seleção fitness-weighted de `algoritmo/tsp.py` como `select_parents(population, fitness_values)`
20. `app/ga/population.py` — extrair `get_coordinates_from_csv()`, `generate_random_population()`, `sort_population()`
21. Mover `algoritmo/distance_matrix.py` → `app/ga/distance_matrix.py` — ajustar import de `calculate_euclidean_distance`
22. Mover `algoritmo/draw_functions.py` → `app/ga/draw_functions.py` (sem mudança de imports)
23. Mover `algoritmo/tsp.py` → `app/ga/tsp.py` — refatorar todos os imports para usar `app.ga.*` e chamar `select_parents()`

#### Fase 5 — Migrar Frontend (*paralela com Fase 3*)

24. `app/ui/Home.py` ← `frontend/app.py` — atualizar paths das `st.Page()` para `app/ui/pages/*`
25. Mover `pages/*.py` (incluindo `entregas.py`) — substituir `os.environ.get("BACKEND_URL", ...)` por import de `app.core.config.BACKEND_URL`

#### Fase 6 — Scripts e Docker (*depende de 2-5*)

26. Criar `scripts/dev.py` — subprocess que roda `uvicorn app.api.main:app` + `streamlit run app/ui/Home.py`
27. Criar `Dockerfile.api` — `COPY app/ data/ scripts/`, CMD uvicorn
28. Criar `Dockerfile.ui` — mesma base, CMD streamlit
29. Atualizar `docker-compose.yml` — build context na raiz, dockerfiles separados

#### Fase 7 — Limpeza (*depende de tudo verificado*)

30. Remover `algoritmo/`, `backend/`, `frontend/`
31. Atualizar `.github/instructions/` e `README.md`

---

### Mapeamento Completo de Arquivos

| Origem | Destino | Ação |
|--------|---------|------|
| `backend/app/database.py` | `app/db/base.py` + `app/db/session.py` + `app/api/dependencies.py` | Split 3 |
| `backend/app/models.py` | `app/db/models/insumo.py` + `app/db/models/veiculo.py` | Split 2 |
| `backend/app/routes/deliveries.py` | `app/api/routes/deliveries.py` | Move |
| `backend/app/schemas/deliveries.py` | `app/api/schemas/deliveries.py` | Move |
| `backend/app/routes/vehicles.py` | `app/api/routes/vehicles.py` | Move |
| `backend/app/schemas/vehicles.py` | `app/api/schemas/vehicles.py` | Move |
| `backend/app/crud.py` | `app/api/crud.py` | Move |
| `backend/app/main.py` | `app/api/main.py` | Reescrita imports |
| `backend/app/routes/*.py` | `app/api/routes/*.py` | Move |
| `backend/app/schemas/*.py` | `app/api/schemas/*.py` | Move |
| `backend/app/seed.py` | `scripts/seed_data.py` | Move |
| `algoritmo/genetic_algorithm.py` | `app/ga/population.py` + `operators/*` + `fitness/*` | Split 5+ |
| `algoritmo/distance_matrix.py` | `app/ga/distance_matrix.py` | Move |
| `algoritmo/draw_functions.py` | `app/ga/draw_functions.py` | Move |
| `algoritmo/tsp.py` | `app/ga/tsp.py` | Move + refatorar |
| `frontend/app.py` | `app/ui/Home.py` | Move |
| `frontend/pages/entregas.py` | `app/ui/pages/entregas.py` | Move |
| `frontend/pages/*.py` | `app/ui/pages/*.py` | Move |
| `backend/data/data.csv` + `algoritmo/data/data.csv` | `data/data.csv` | Unificar |
| `backend/Dockerfile` + `frontend/Dockerfile` | `Dockerfile.api` + `Dockerfile.ui` | Reescritos |
| 3× `requirements.txt` | `requirements.txt` | Mesclado |

---

### Verificação

1. `uvicorn app.api.main:app` → `GET /insumos` retorna 60 registros, seed funciona, e `GET /entregas` responde
2. `streamlit run app/ui/Home.py` → páginas renderizam (incluindo Entregas), CRUD/listagem funciona contra a API
3. `python -m app.ga.tsp` → Pygame abre, GA evolui visualmente
4. `docker compose up --build` → API em `:8000/docs`, UI em `:8501`
5. `python scripts/dev.py` → ambos os serviços iniciam
6. Zero `ModuleNotFoundError` em qualquer módulo

### Decisões

- **Só migração** — nenhum conceito novo (NSGA-II, experiments, reports, services layer)
- **crud.py simples** — fica como `app/api/crud.py`, sem repository pattern
- **GA split** — `genetic_algorithm.py` dividido em operators + fitness + population
- **Pygame em `ga/`** — visualização faz parte do módulo do algoritmo
- **1 requirements.txt** — sem pyproject.toml
- **2 containers Docker** — API e UI separados, contexto de build na raiz
- **Bloco `__main__`** de `genetic_algorithm.py` removido (redundante com `tsp.py`)
