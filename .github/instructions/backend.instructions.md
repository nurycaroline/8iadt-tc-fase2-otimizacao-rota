---
applyTo: "backend/**"
---

# Backend — FastAPI + SQLAlchemy + SQLite

## Stack

- FastAPI com async (lifespan context manager)
- SQLAlchemy 2.0 com engine async (`create_async_engine` + `aiosqlite`)
- Pydantic v2 para schemas (usar `model_config = {"from_attributes": True}`)
- SQLite como banco de dados (`insumos.db`)

## Convenções

- Rotas em `APIRouter` separado (`app/routes.py`), incluído no `app/main.py` via `app.include_router(router)`
- Prefixo das rotas de insumos: `/insumos`
- Injeção de sessão do banco via `Depends(get_db)` com `AsyncSession`
- Funções CRUD em `app/crud.py`, separadas das rotas
- Models SQLAlchemy em `app/models.py` usando `Mapped` e `mapped_column`
- Schemas Pydantic em `app/schemas.py`: `InsumoBase`, `InsumoCreate`, `InsumoResponse`

## Tratamento de Erros

- Usar `HTTPException` do FastAPI para erros (404 para recurso não encontrado, etc.)
- Mensagens de erro em português (ex: "Insumo não encontrado")

## CORS

- CORS habilitado com `CORSMiddleware` para permitir acesso do frontend Streamlit
- Em desenvolvimento: `allow_origins=["*"]` — restringir em produção

## Seed

- Na inicialização (lifespan), criar tabelas e executar seed via `app/seed.py`
- O seed lê `data/data.csv` e popula a tabela `insumos` se estiver vazia
- CSV contém: latitude, longitude, remedio, dias_para_entrega, prioridade

## Endpoints

| Método | Path              | Descrição          | Status |
|--------|-------------------|--------------------|--------|
| GET    | /insumos          | Listar todos       | 200    |
| GET    | /insumos/{id}     | Buscar por ID      | 200    |
| POST   | /insumos          | Criar novo         | 201    |
| PUT    | /insumos/{id}     | Atualizar          | 200    |
| DELETE | /insumos/{id}     | Deletar            | 204    |
