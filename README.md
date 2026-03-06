# Tech Challenge - Fase 2 — Otimização de Rota

Sistema de otimização de rotas para distribuição de medicamentos em São Paulo utilizando algoritmo genético (TSP — Travelling Salesman Problem).

## Estrutura do Projeto

```
├── algoritmo/          # Algoritmo genético + visualização Pygame
│   ├── tsp.py
│   ├── genetic_algorithm.py
│   ├── draw_functions.py
│   └── data/data.csv
├── backend/            # API FastAPI + SQLite
│   ├── app/
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── crud.py
│   │   ├── routes.py
│   │   ├── database.py
│   │   └── seed.py
│   └── data/data.csv
├── frontend/           # Interface Streamlit (3 páginas)
│   ├── app.py
│   └── pages/
│       ├── rota.py
│       ├── insumos.py
│       └── chat.py
└── docker-compose.yml
```

---

## Como executar com Docker

Pré-requisito: [Docker](https://docs.docker.com/get-docker/) instalado.

```bash
docker compose up --build
```

| Serviço   | URL                          |
|-----------|------------------------------|
| Backend   | http://localhost:8000        |
| Swagger   | http://localhost:8000/docs   |
| Frontend  | http://localhost:8501        |

Para encerrar:

```bash
docker compose down
```

---

## Como executar localmente

### Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

A API estará disponível em http://localhost:8000 e a documentação Swagger em http://localhost:8000/docs.

### Frontend (Streamlit)

Em outro terminal:

```bash
cd frontend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
BACKEND_URL=http://localhost:8000 streamlit run app.py --server.port=8501
```

O frontend estará disponível em http://localhost:8501.

---

## Endpoints da API

Documentação interativa completa disponível em http://localhost:8000/docs (Swagger UI).

| Método   | Endpoint          | Descrição              |
|----------|-------------------|------------------------|
| `GET`    | `/insumos`        | Listar todos os insumos |
| `GET`    | `/insumos/{id}`   | Buscar insumo por id   |
| `POST`   | `/insumos`        | Criar novo insumo      |
| `PUT`    | `/insumos/{id}`   | Atualizar insumo       |
| `DELETE` | `/insumos/{id}`   | Deletar insumo         |

### Modelo de dados — Insumo

| Campo              | Tipo    | Descrição                         |
|--------------------|---------|-----------------------------------|
| `id`               | int     | Identificador (auto-gerado)       |
| `latitude`         | float   | Latitude do ponto de entrega      |
| `longitude`        | float   | Longitude do ponto de entrega     |
| `remedio`          | string  | Nome do medicamento               |
| `dias_para_entrega`| int     | Prazo em dias para entrega        |
| `prioridade`       | int     | Nível de prioridade (1-3)         |

O banco de dados é populado automaticamente com 60 pontos de entrega a partir do arquivo `data.csv` no primeiro startup.

---

## Algoritmo Genético (Pygame)

O módulo `algoritmo/` contém a implementação original do algoritmo genético para o problema do caixeiro-viajante (TSP) com visualização via Pygame.

### Dependências

- Python 3.14+
- Pygame

### Instalação (macOS)

```bash
brew install sdl2 sdl2_image sdl2_mixer sdl2_ttf pkg-config
```

### Execução

```bash
cd algoritmo
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python tsp.py
```
