# Tech Challenge - Fase 2 — Otimização de Rota 🚚💊

Sistema de otimização de rotas para distribuição de medicamentos utilizando **NSGA-II** (Non-dominated Sorting Genetic Algorithm II) para otimização multi-objetivo de rotas com múltiplos veículos.

O algoritmo otimiza simultaneamente dois objetivos conflitantes:
- **Distância total** percorrida pela frota
- **Penalidade de prioridade** — entregas de alta urgência devem ser realizadas primeiro

## 📂 Estrutura do Projeto

```
├── app/                    # Pacote principal da aplicação
│   ├── core/               # Configuração central (settings, logging)
│   ├── domain/             # Entidades conceituais do problema
│   ├── ga/                 # Algoritmo genético
│   │   ├── operators/      # Crossover (OX) e mutação
│   │   ├── fitness/        # Distância e penalidade de prioridade
│   │   ├── nsga2/          # Motor NSGA-II multi-veículo
│   │   │   ├── config.py       # NSGA2Config (dataclass de configuração)
│   │   │   ├── engine.py       # Loop geracional e avaliação
│   │   │   ├── individual.py   # Indivíduo com giant-tour + separadores
│   │   │   ├── population.py   # Inicialização (random, k-means, híbrida)
│   │   │   ├── sorting.py      # Fast non-dominated sort + crowding distance
│   │   │   ├── selection.py    # Torneio binário
│   │   │   └── local_search.py # 2-opt por sub-rota
│   │   ├── individual.py       # Stop, Separator, Gene
│   │   ├── genetic_algorithm.py # GA legado (single-vehicle)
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
│   ├── dev.py               # Roda API + Streamlit localmente
│   ├── seed_data.py         # Popular banco com dados de teste
│   ├── nsga2_visualizer.py  # Visualizador NSGA-II multi-veículo
│   └── pygame_visualizer.py # Visualizador GA legado (single-vehicle)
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

# 🛠️ Tecnologias e Estabilidade
Este projeto foi homologado para garantir compatibilidade com bibliotecas de IA e Visão Computacional:

**Python:** 3.14 

**Gerenciamento de Dependências:** pyproject.toml (Padrão PEP 621)

**Ambiente Virtual:** .venv

---

## 🚀 Como executar com Docker

Pré-requisito: [Docker](https://docs.docker.com/get-docker/) instalado.

1. **Configurar variáveis:**

```bash
cp .env.example .env
```
2. **Subir os serviços:**

```bash
docker compose up --build
```

| Serviço   | URL                          |
|-----------|------------------------------|
| API       | http://localhost:8000        |
| Swagger   | http://localhost:8000/docs   |
| UI        | http://localhost:8501        |

3. **Para encerrar:**

```bash
docker compose down
```

---

## 💻 Como executar localmente

1. **Preparar Ambiente**

```bash
python -m venv .venv
source .venv/Scripts/activate  # No Git Bash
cp .env.example .env
```

2. **Instalação Dependências**

```bash
pip install -e ".[gui]"
```

3. **Execução** 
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

## Chat
Para usar o chat é necessário usar um api key do gemini no `.env`.
- Duplique o arquivo `.env.example`e renomeie-o para .env.

Para criar uma key para testar, basta entrar no site `aistudio.google.com/app`, logar, clicar em Dashboard, criar um Projeto e criar gratuitamente uma chave de API.

Após criar a chave, cole-a na variável de ambiente `GEMINI_API_KEY`.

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
| `prioridade`        | int     | Nível de prioridade (1-3)         |

O banco de dados é populado automaticamente com os pontos de entrega de `data/data.csv` no primeiro startup.

Para popular o banco manualmente:

```bash
python scripts/seed_data.py
```

---

## NSGA-II — Otimização Multi-Objetivo

O sistema utiliza o algoritmo NSGA-II para otimizar rotas de múltiplos veículos simultaneamente. Diferente de uma abordagem de fitness ponderado, o NSGA-II mantém um **fronte de Pareto** — um conjunto de soluções onde nenhuma é estritamente melhor que outra em todos os objetivos.

### Codificação

Cada indivíduo é um **giant-tour com separadores**: uma permutação de todas as paradas intercalada com tokens `Separator` que delimitam as rotas de cada veículo. Isso permite que o algoritmo otimize tanto a ordem das entregas quanto a atribuição de paradas a veículos.

### Objetivos

| Objetivo | Descrição |
|---|---|
| Distância total | Soma das distâncias de todas as rotas (ida e volta ao depósito) |
| Penalidade de prioridade | Soma de inversões ponderadas — penaliza entregas de alta prioridade posicionadas depois de entregas de baixa prioridade |

### Configuração

Todos os parâmetros são centralizados em `NSGA2Config` (`app/ga/nsga2/config.py`): tamanho da população, gerações, taxa de mutação, 2-opt, e estratégia de inicialização.

---

## Visualizadores Pygame

### Dependências de sistema (macOS)

```bash
brew install sdl2 sdl2_image sdl2_mixer sdl2_ttf pkg-config
```

### Instalação

```bash
pip install -r requirements-pygame.txt
```

### Visualizador NSGA-II (multi-veículo)

```bash
PYTHONPATH=. python scripts/nsga2_visualizer.py
```

Exibe a evolução do NSGA-II em tempo real com:
- Mapa com rotas coloridas por veículo
- Gráficos de distância e penalidade de prioridade ao longo das gerações
- Scatter plot do fronte de Pareto (toda a população + fronte em destaque)
- Barras de prioridade por veículo

**Controles:**

| Tecla | Ação |
|---|---|
| `P` | Pausar / Retomar |
| `→` | Avançar uma geração (quando pausado) |
| `1` | Exibir indivíduo com menor distância |
| `2` | Exibir indivíduo com menor penalidade de prioridade |
| `3` | Exibir indivíduo mais equilibrado |
| `S` | Alternar exibição do segundo melhor |
| `Q` / `ESC` | Sair |
| Clique no scatter | Selecionar indivíduo do fronte (pausa automaticamente) |

### Visualizador GA legado (single-vehicle)

```bash
PYTHONPATH=. python scripts/pygame_visualizer.py
```
