---
applyTo: "app/api/**"
---

# Backend — FastAPI + SQLAlchemy + SQLite

## Stack

- FastAPI com async (lifespan context manager)
- SQLAlchemy 2.0 com engine async (`create_async_engine` + `aiosqlite`) em `app/db/session.py`
- Pydantic v2 para schemas (usar `model_config = {"from_attributes": True}`)
- SQLite como banco de dados (arquivo `.db` definido nas configs em `app/core`/`app/db`)

## Estrutura

- `app/api/main.py` — inicialização da aplicação FastAPI e inclusão de rotas
- `app/api/routes/` — módulos de rotas (ex.: `supplies.py`, `vehicles.py`, `deliveries.py`, `chat.py`)
- `app/api/schemas/` — modelos Pydantic de entrada/saída
- `app/api/dependencies.py` — dependências reutilizáveis (injeção de sessão, etc.)
- `app/db/base.py` — base declarativa do SQLAlchemy
- `app/db/session.py` — criação de engine e sessão async
- `app/db/models/` — modelos SQLAlchemy usando `Mapped` e `mapped_column`
- `app/db/repositories/` — operações de acesso a dados (CRUD)
- `app/db/seed.py` — lógica de seed do banco

## Convenções

- Rotas organizadas em `APIRouter` separados em `app/api/routes/`, incluídos em `app/api/main.py`
- Prefixos de rotas por recurso (ex.: `/insumos`, `/veiculos`, etc.)
- Injeção de sessão do banco via dependência que retorna `AsyncSession`
- Lógica de acesso a dados em repositórios (`app/db/repositories/*`), não dentro das rotas
- Schemas Pydantic em `app/api/schemas/*` com modelos separados para criação/leitura

## Tratamento de Erros

- Usar `HTTPException` do FastAPI para erros (404 para recurso não encontrado, etc.)
- Mensagens de erro em português (ex.: "Insumo não encontrado")

## CORS

- CORS habilitado com `CORSMiddleware` para permitir acesso da UI em Streamlit
- Em desenvolvimento: `allow_origins=["*"]` — restringir em produção

## Seed

- Na inicialização, criar tabelas e executar seed via `app/db/seed.py`
- O seed lê `data/data.csv` e popula as tabelas se estiverem vazias
- CSV contém: `latitude`, `longitude`, `remedio`, `dias_para_entrega`, `prioridade`

## Endpoints de Insumos (referência)

| Método | Path           | Descrição          | Status |
|--------|----------------|--------------------|--------|
| GET    | /insumos/      | Listar todos       | 200    |
| GET    | /insumos/{id}  | Buscar por ID      | 200    |
| POST   | /insumos/      | Criar novo         | 201    |
| PUT    | /insumos/{id}  | Atualizar          | 200    |
| DELETE | /insumos/{id}  | Deletar            | 204    |

