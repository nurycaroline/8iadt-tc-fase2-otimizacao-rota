# Tech Challenge - Fase 2 — Otimização de Rota

Sistema de otimização de rotas para distribuição de medicamentos utilizando algoritmo genético (TSP — Travelling Salesman Problem).

## Estrutura do Projeto

```
├── app/                    # Pacote principal da aplicação
│   ├── core/               # Configuração central (settings, logging)
│   ├── domain/             # Entidades conceituais do problema
│   ├── ga/                 # Algoritmo genético
│   │   ├── operators/
│   │   ├── fitness/
│   │   ├── genetic_algorithm.py
│   │   ├── distance_matrix.py
│   │   └── draw_functions.py
│   ├── services/           # Orquestração da lógica do sistema
│   ├── analytics/          # Análise de resultados
│   ├── llm/                # Integração com LLM
│   ├── db/                 # Banco de dados
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── base.py
│   │   ├── session.py
│   │   └── seed.py
│   ├── api/                # FastAPI
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── main.py
│   │   └── dependencies.py
│   └── ui/                 # Interface Streamlit
│       ├── pages/
│       ├── components/
│       └── Home.py
├── data/
│   └── data.csv
├── scripts/
│   ├── dev.py              # Roda API + Streamlit localmente
│   ├── seed_data.py        # Popular banco com dados de teste
│   └── pygame_visualizer.py
├── tests/
│   ├── ga/
│   ├── api/
│   └── services/
├── notebooks/
├── requirements.txt
├── requirements-pygame.txt
├── .env.example
├── Dockerfile
└── docker-compose.yml
```

---

---

## Como executar com Docker

Pré-requisito: [Docker](https://docs.docker.com/get-docker/) instalado.

```bash
docker compose up --build
```

| Serviço   | URL                          |
|-----------|------------------------------|
| API       | http://localhost:8000        |
| Swagger   | http://localhost:8000/docs   |
| UI        | http://localhost:8501        |

Para encerrar:

```bash
docker compose down
```

---

## Como executar localmente

### Pré-requisitos

```bash
python3 -m venv ambiente_virtual
source ambiente_virtual/bin/activate
pip install -r requirements.txt
export PYTHONPATH=.
```

`export PYTHONPATH=.` torna o pacote `app/` acessível para todos os scripts Python executados a partir da raiz do projeto. Deve ser executado sempre que abrir um novo terminal.

> Para usar o visualizador Pygame, instale também: `pip install -r requirements-pygame.txt`

Copie o arquivo de variáveis de ambiente:

```bash
cp .env.example .env
```

### API + UI juntos

```bash
python scripts/dev.py
```

A API estará em http://localhost:8000 e a UI em http://localhost:8501.

### API (FastAPI) separadamente

```bash
uvicorn app.api.main:app --reload
```

### UI (Streamlit) separadamente

```bash
streamlit run app/ui/Home.py --server.port=8501
```

---

## Endpoints da API

Documentação interativa disponível em http://localhost:8000/docs (Swagger UI).

| Método   | Endpoint          | Descrição               |
|----------|-------------------|-------------------------|
| `GET`    | `/insumos/`       | Listar todos os insumos |
| `GET`    | `/insumos/{id}`   | Buscar insumo por id    |
| `POST`   | `/insumos/`       | Criar novo insumo       |
| `PUT`    | `/insumos/{id}`   | Atualizar insumo        |
| `DELETE` | `/insumos/{id}`   | Deletar insumo          |

### Modelo de dados — Insumo

| Campo               | Tipo    | Descrição                         |
|---------------------|---------|-----------------------------------|
| `id`                | int     | Identificador (auto-gerado)       |
| `latitude`          | float   | Latitude do ponto de entrega      |
| `longitude`         | float   | Longitude do ponto de entrega     |
| `remedio`           | string  | Nome do medicamento               |
| `dias_para_entrega` | int     | Prazo em dias para entrega        |
| `prioridade`        | int     | Nível de prioridade (1-3)         |

O banco de dados é populado automaticamente com os pontos de entrega de `data/data.csv` no primeiro startup.

Para popular o banco manualmente:

```bash
python scripts/seed_data.py
```

---

## Visualizador Pygame (algoritmo genético)

Executa o algoritmo genético com visualização em tempo real via Pygame.

### Dependências de sistema (macOS)

```bash
brew install sdl2 sdl2_image sdl2_mixer sdl2_ttf pkg-config
```

### Instalação

```bash
pip install -r requirements-pygame.txt
```

### Execução

```bash
python scripts/pygame_visualizer.py
```
