# Tech Challenge - Fase 2 — Otimização de Rota - Grupo 12 (IA para Devs) 🚚💊



Este projeto implementa uma solução avançada de **Otimização de Rotas Multi-veículo (VRP)** utilizando Algoritmos Genéticos de ponta para a distribuição de medicamentos e insumos hospitalares. O sistema resolve o desafio do **mTSP (Multiple Traveling Salesmen Problem)** integrando o motor **NSGA-II** e o otimizador **TPS**.

* Relatório técnico: [https://docs.google.com/document/d/10xGsopD-duku54v-r-atPv30Px79sDMGQCylZRqrluc](https://docs.google.com/document/d/10xGsopD-duku54v-r-atPv30Px79sDMGQCylZRqrluc)
* Vídeo de apresentação: [https://youtu.be/VVJREQqpNKw](https://youtu.be/VVJREQqpNKw)


---
## 👥 Nosso Grupo - Grupo 12

* **Ana Paula Rodrigues Pereira** (RM 369663) - [aninha-felicio@hotmail.com](mailto:aninha-felicio@hotmail.com)
* **Debora Priscila de Oliveira** (RM 370133) - [deborapoh@gmail.com](mailto:deborapoh@gmail.com)
* **Leander Seefeld** (RM 370115) - [leanseefeld@gmail.com](mailto:leanseefeld@gmail.com)
* **Nurielly Caroline Brizola** (RM 370109) - [nurycaroline@gmail.com](mailto:nurycaroline@gmail.com)

---

## 🧠 Inteligência da Solução e Algoritmos

Conforme os requisitos do desafio, a solução foca em quatro pilares técnicos:

### 1. NSGA-II — Otimização Multi-Objetivo
Diferente de abordagens de peso único, utilizamos o **NSGA-II** para gerenciar objetivos conflitantes de forma independente através da **Fronteira de Pareto**:
* **Distância Total:** Minimização da quilometragem percorrida pela frota.
* **Penalidade de Prioridade:** Minimização de inversões, garantindo que entregas urgentes (Prioridade 1) sejam realizadas antes das comuns.

### 2. Tratamento de Restrições Reais (TPS Engine)
O motor **Transportation Problem Solver (TPS)** garante a viabilidade logística das rotas:
* **Capacidade de Carga:** Restrições "Hard" de Peso (kg) e Volume (m³).
* **Múltiplos Veículos:** Gerenciamento de frota heterogênea com custos operacionais distintos.
* **Giant-Tour Encoding:** Uso de delimitadores dinâmicos para otimizar a atribuição de paradas por veículo.

### 3. Integração com LLM (Gemini)
Utilizamos IA Generativa para humanizar a logística:
* **Relatórios e Instruções:** O assistente gera insights sobre as rotas otimizadas.
* **Consulta Semântica:** O usuário pode perguntar sobre o status da frota e detalhes das entregas em linguagem natural.

### 4. Visualizações Analíticas (Pygame)
Implementamos visualizadores em tempo real para monitorar a convergência do algoritmo, exibindo o mapa de rotas, o gráfico do Fronte de Pareto e barras de impacto de fitness.

---

## 📂 Estrutura do Projeto

```
├── app/                    # Pacote principal da aplicação
│   ├── core/               # Configuração central (settings, logging)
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
│   │   ├── tps_multi/      # Motor TPS multi-veículo
│   │   ├── model/          # DTOs/resultados de roteirização
│   │   ├── individual.py       # Stop, Separator, Gene
│   │   ├── genetic_algorithm.py # GA legado (single-vehicle) / Algoritmo TSP base
│   │   ├── distance_matrix.py
│   │   ├── population.py
│   │   └── utils.py
│   ├── services/           # Orquestração da lógica do sistema
│   ├── analytics/          # Análise de resultados
│   ├── llm/                # Integração com LLM
│   ├── db/                 # Banco de dados
│   │   ├── models/
│   │   ├── repositories/
│   │   ├── base.py
│   │   ├── enums.py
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
│   ├── insumos.csv
│   ├── vehicles.csv
│   └── optimizer.db
├── scripts/
│   ├── dev.py                  # Roda API + Streamlit localmente
│   ├── seed_data.py            # Popular banco com dados de teste
│   ├── insumos_map_editor.html # Edição lat/lon do insumos.csv no mapa
│   ├── nsga2_visualizer.py     # Visualizador NSGA-II multi-veículo
│   ├── pygame_visualizer.py    # Visualizador GA legado (single-vehicle)
│   └── tps_multi_visualizer.py # Visualizador mTPS multi-veículo
├── tests/
│   ├── integration/        # Testes de integração
│   └── units/              # Testes unitários
├── notebooks/
├── pyproject.toml
├── pytest.ini
├── .env.example
├── Dockerfile
└── docker-compose.yml
```

---

# 🛠️ Tecnologias e Estabilidade
Este projeto foi homologado para garantir compatibilidade com bibliotecas de IA e Visão Computacional:

1. **Python:** 3.14 

2. **Gerenciamento de Dependências:** pyproject.toml (Padrão PEP 621)

3. **Ambiente Virtual:** .venv

4. **Framework Web:** FastAPI (Assíncrono)

5. **Interface:** Streamlit

6. **Visualização:** Pygame (Monitoramento de convergência e Pareto)

7. **ORM:** SQLAlchemy (Async) com SQLite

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
pip install -e ".[gui,dev]"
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

### Testes (unit + integration)

```bash
source .venv/bin/activate && pytest -q
```

---

## 💬 Chat Inteligente (LLM)
Para usar o chat é necessário usar um api key do gemini no `.env`.
- Duplique o arquivo `.env.example`e renomeie-o para .env.

Para criar uma key para testar, basta entrar no site `aistudio.google.com/app`, logar, clicar em Dashboard, criar um Projeto e criar gratuitamente uma chave de API.

Após criar a chave, cole-a na variável de ambiente `GEMINI_API_KEY`.

---

## 📡 Endpoints da API

Documentação interativa disponível em [http://localhost:8000/docs](http://localhost:8000/docs) (Swagger UI).

### 📦 Insumos (Suprimentos)
| Método   | Endpoint          | Descrição                                   |
|----------|-------------------|---------------------------------------------|
| `GET`    | `/insumos/`       | Listar todos os insumos cadastrados         |
| `GET`    | `/insumos/{id}`   | Buscar detalhes de um insumo específico     |
| `POST`   | `/insumos/`       | Criar novo insumo (ponto de entrega)        |
| `PUT`    | `/insumos/{id}`   | Atualizar dados de um insumo existente      |
| `DELETE` | `/insumos/{id}`   | Remover um insumo da base de dados          |

### 🚛 Veículos (Frota)
| Método   | Endpoint           | Descrição                                  |
|----------|--------------------|--------------------------------------------|
| `GET`    | `/veiculos/`       | Listar todos os veículos da frota          |
| `GET`    | `/veiculos/{id}`   | Buscar detalhes de um veículo específico   |
| `POST`   | `/veiculos/`       | Cadastrar novo veículo com suas capacidades|
| `PUT`    | `/veiculos/{id}`   | Atualizar informações técnicas do veículo  |
| `DELETE` | `/veiculos/{id}`   | Remover um veículo da frota                |

### ⚡ Roteirizações (Motor GA/NSGA-II)
| Método   | Endpoint                      | Descrição |
|----------|-------------------------------|-----------|
| `GET`    | `/roteirizacoes/`             | Listar roteirizações |
| `GET`    | `/roteirizacoes/{id}`         | Detalhe de uma roteirização (soluções e roteiros) |
| `POST`   | `/roteirizacoes/otimizar`     | Disparar otimização (NSGA-II + TPS); corpo JSON com `veiculo_ids`, `insumo_ids`, `data_programada`, `cidade_origem`, opcional `forcar_substituicao` |
| `DELETE` | `/roteirizacoes/{id}`         | Excluir uma roteirização e cascata (soluções, roteiros, paradas) |

### 💬 Assistente (Chat LLM)
| Método   | Endpoint          | Descrição                                                |
|----------|-------------------|----------------------------------------------------------|
| `GET`    | `/chat/`          | Verificar o status e disponibilidade do assistente       |
| `POST`   | `/chat/`          | Interação em linguagem natural (Gemini) sobre as rotas   |

---

## 🛠️ Fluxo de Funcionamento

### 📦 Gestão de Dados Mestres (`/insumos` e `/veiculos`)
Antes de qualquer otimização, o sistema exige a alimentação da base de dados:
* **Insumos:** Representam os pontos de demanda. Cada registro carrega coordenadas geográficas, nível de prioridade (urgência) e métricas físicas (peso e volume) essenciais para o cálculo de capacidade.
* **Veículos:** Define a frota disponível. O sistema utiliza as capacidades de carga (kg) e volumétrica (m³) cadastradas aqui como restrições "hard" durante a fase de divisão de rotas no algoritmo genético.

### 🖥️ Roteirização na interface (Streamlit)
* **Criar Roteirização:** o seletor **Cidade de origem** define o depósito da otimização; o valor é enviado no corpo de `POST /roteirizacoes/otimizar` e gravado em `roteirizacoes.cidade_origem`.
* **Roteirizações:** a listagem inclui a coluna **Cidade de origem** para cada roteirização salva.

### ⚡ Otimização de Rota (`POST /roteirizacoes/otimizar`)
Este é o endpoint principal de execução do sistema. Ele realiza um processo robusto em três etapas:

1.  **Validação de Agendamento:** O sistema verifica se já existe uma roteirização para o par **`data_programada` + `cidade_origem`** (por exemplo, São Paulo e Curitiba no mesmo dia geram duas roteirizações distintas). Se já existir uma para essa combinação, a API responde **409** até que se envie `forcar_substituicao=true` para substituir apenas aquele registro.
2.  **Execução Híbrida (Dual Engine):**
    * **NSGA-II:** Busca o equilíbrio ideal entre a distância total e a penalidade de prioridade (atendimento aos prazos), gerando a Fronteira de Pareto.
    * **mTSP com Restrições (Bin Packing):** Otimiza a jornada de cada veículo. O algoritmo distribui os insumos respeitando rigorosamente os limites de **peso (kg)** e **volume (m³)** da frota selecionada.
3.  **Persistência e Estado:** Os resultados são salvos no banco de dados com rastreabilidade total, vinculando cada parada ao seu respectivo veículo e ordem de entrega.

### 🤖 Chat Inteligente
O Chat integrado atua como uma interface de consulta de alto nível com **consciência logística**:

* **Direcionamento de UI:** O assistente identifica pedidos de criação de rotas e orienta o uso da interface gráfica para garantir que parâmetros técnicos (como IDs de veículos) sejam selecionados corretamente.
* **Consulta Semântica via Tools:** O LLM (Gemini) traduz perguntas naturais em buscas estruturadas. Ele consegue cruzar dados de roteirizações concluídas com placas de veículos e datas específicas.
* **Heurísticas de Contexto (Follow-up):** O sistema mantém a memória da sessão, permitindo que o usuário responda perguntas de esclarecimento (como informar uma data ou ID) de forma direta, mantendo o fluxo da investigação logística.

---

## 🗄️ Arquitetura de Dados e Persistência

O sistema utiliza **SQLAlchemy 2.0** com mapeamento assíncrono para gerenciar a complexa hierarquia de dados gerada pelos algoritmos de otimização.

### 🧬 Modelos de Dados (Entidades)

#### 📦 Insumo (`insumos`)
Representa os itens médicos e seus pontos de demanda.

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | Integer | Chave primária (Auto-incremento) |
| `latitude` / `longitude` | Float | Coordenadas GPS do ponto de entrega |
| `remedio` | String | Nome do medicamento ou insumo médico |
| `prioridade` | Integer | Nível de urgência (1: Alta, 2: Média, 3: Baixa) |
| `volume_m3` | Float | Volume ocupado pelo item (m³) |
| `peso_gr` | Float | Peso do item em gramas |
| `cidade` | String | Nome da cidade de destino |

#### 🚛 Veículo (`veiculos`)
Define as capacidades e custos operacionais da frota disponível.

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | Integer | Chave primária |
| `placa` | String | Identificação única do veículo |
| `capacidade_kg` | Float | Carga máxima suportada em quilogramas |
| `volume_m3` | Float | Capacidade volumétrica máxima do baú |
| `velocidade_media_kmh`| Float | Velocidade estimada para cálculos de tempo |
| `custo_por_km` | Float | Custo operacional por quilômetro percorrido |

#### 🧬 Roteirização (`roteirizacoes`)
Entidade mestre que agrupa uma tentativa de otimização para uma **data** e uma **cidade de origem** (depósito). A unicidade operacional é **uma roteirização por par (data, cidade de origem)**; coordenadas de origem (`origem_lat` / `origem_lon`) derivam da cidade escolhida na API.

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `status` | String | Estado do processo (`pendente`, `executando`, `concluida`, `falha`) |
| `config_algoritmo` | JSON | Snapshot das configurações de cada algoritmo (população, gerações, etc.) |
| `data_programada` | Date | Data prevista para a realização das entregas |
| `cidade_origem` | String ou null | Identificador da cidade de origem (`sao_paulo`, `florianopolis`, `blumenau`, `curitiba`); registros antigos podem estar nulos |
| `origem_lat` / `origem_lon` | Float | Coordenadas do depósito usadas na otimização |
| `veiculo_ids` | JSON | Lista de IDs dos veículos alocados nesta rodada |
| `insumo_ids` | JSON | Lista de IDs dos insumos incluídos |
| `error_message` | String | Mensagem de erro em caso de falha na execução |

#### 🏆 Solução (`solucoes`)
Representa uma solução persistida para a roteirização. No NSGA-II, até **três** linhas são geradas — arquétipos escolhidos no **frente de Pareto deduplicado** (rank 0), não o fronte inteiro.

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `fitness_distancia` | Float | Custo total de distância da solução |
| `fitness_prioridade` | Float | Penalidade total por inversão de prioridades |
| `ranking` | Integer | Ordem da solução na lista retornada (1…n, n ≤ 3 no NSGA-II) |
| `objetivo_destaque` | String ou null | Ver tabela abaixo |

**Valores de `objetivo_destaque`**

| Valor | Significado |
| :--- | :--- |
| `distancia` | NSGA-II: menor `total_distance` entre os indivíduos únicos do frente (rank 0). |
| `prioridade` | NSGA-II: menor `total_priority_penalty` nesse mesmo conjunto (quando não é a mesma rota que `distancia`). |
| `equilibrada` | NSGA-II: melhor equilíbrio (métrica `balance_metric` em `NSGA2Config`), entre candidatos que não receberam `distancia` / `prioridade` / `ambos`. |
| `ambos` | NSGA-II: a mesma rota minimiza distância e penalidade de prioridade. |
| `tsp` | Ramo TSP / `run_tps_optimization` (não NSGA-II). |
| `null` | Sem rótulo (se aplicável em outros fluxos). |

#### 🗺️ Roteiro e Parada (`roteiros` e `paradas`)
O detalhamento logístico final.
* **Roteiro:** Vincula um veículo a uma solução específica e armazena sua distância individual.
* **Parada:** Representa um nó na sequência de entregas, vinculando um `insumo_id` a uma `sequencia` numérica dentro de um roteiro.

---

## 🛠️ Fluxo de Relacionamentos e Integridade

### 🔗 Hierarquia de Dados
1. Uma **Roteirização** contém múltiplas **Soluções** (opções do Fronte de Pareto).
2. Cada **Solução** é composta por vários **Roteiros** (um para cada veículo utilizado).
3. Cada **Roteiro** possui uma lista ordenada de **Paradas**, que referenciam os **Insumos** originais.

### 💾 Integridade e Cascade
O modelo utiliza `cascade="all, delete-orphan"` em toda a árvore de dependências. Ao deletar uma **Roteirização**, o sistema remove automaticamente todas as soluções, roteiros e paradas vinculados, garantindo um banco de dados limpo e sem registros órfãos.

---

## 🥗 Seed de Dados (Inicialização)

Para garantir que o sistema esteja pronto para uso imediato, implementamos um script de **Seed Automático** que popula as tabelas essenciais no primeiro startup.

### ⚙️ Funcionamento do Seed
O processo evita duplicidade através de uma verificação de existência:
1. **Insumos via CSV:** Busca o arquivo `data/insumos.csv`. Processa cada linha normalizando cidades para minúsculas e convertendo métricas físicas para cálculos de capacidade.
2. **Frota de Veículos via CSV:** Lê o arquivo `data/vehicles.csv` e insere os veículos na base, cobrindo desde unidades leves (20kg) até caminhões de grande porte (4500kg).

### 🚛 Frota Inicial (Exemplos)

| Placa | Cap. Carga (kg) | Volume (m³) | Velocidade (km/h) | Custo/km |
| :--- | :--- | :--- | :--- | :--- |
| ABC-1234 | 4500 | 80 | 60 | 11.20 |
| MNO-7890 | 650 | 49 | 100 | 4.27 |
| PQR-1122 | 20 | 35 | 70 | 4.27 |

---

## 📂 Como Popular Manualmente
Caso precise resetar ou forçar a inserção dos dados de teste:

```bash
python scripts/seed_data.py
```

Caso deseje começar "do zero", descartando todas as otimizações salvas anteriormente, apague a base SQLite antes de executar o comando acima:

```bash
rm data/optimizer.db
```

---

## 🧬 NSGA-II — Otimização Multi-Objetivo

O sistema utiliza o algoritmo **NSGA-II** (Non-dominated Sorting Genetic Algorithm II) para otimizar rotas de múltiplos veículos simultaneamente. Diferente de uma abordagem de fitness ponderado (onde os objetivos são somados), o NSGA-II mantém um **Fronte de Pareto** — um conjunto de soluções de elite onde nenhuma é estritamente melhor que outra em todos os objetivos ao mesmo tempo.

### 🧩 Codificação: Giant-Tour com Separadores

Cada indivíduo na população é representado por um **Giant-Tour com Separadores**:
* **Estrutura:** Uma permutação única de todas as paradas intercalada com tokens `Separator`.
* **Flexibilidade:** Essa codificação permite que o algoritmo otimize, em um único cromossomo, tanto a ordem das entregas (sequenciamento) quanto a atribuição de quais paradas pertencem a cada veículo.

### 🎯 Objetivos de Otimização

O motor busca o equilíbrio ideal entre dois eixos conflitantes:

| Objetivo | Descrição |
| :--- | :--- |
| **Distância Total** | Soma das distâncias de todas as rotas individuais (incluindo ida e volta ao depósito). |
| **Penalidade de Prioridade** | Soma de inversões ponderadas. Penaliza soluções onde entregas de alta prioridade são posicionadas após entregas de baixa prioridade, dentro de uma mesma rota. |

Veículos ociosos são permitidos e desbalanceamento de carga entre veículos não é penalizado.

### ⚙️ Configuração do Motor (`NSGA2Config`)

Os parâmetros de controle da evolução estão centralizados em `app/ga/nsga2/config.py`, permitindo o ajuste fino do desempenho do algoritmo:

#### 👥 População e Estratégia Híbrida
* **Tamanho da População:** 250 indivíduos.
* **Gerações:** 200 épocas de evolução.
* **Estratégia Híbrida (Hybrid):** A Geração 0 é construída para acelerar a convergência usando:
    * **40% Random:** Garante a exploração de novas áreas do espaço de busca.
    * **30% K-Means + Nearest Neighbor (NN):** Agrupamento espacial com sequenciamento guloso.
    * **30% K-Means + Convex Hull:** Agrupamento espacial focado no contorno geométrico das rotas.

#### 🛠️ Operadores e Busca Local
* **Probabilidade de Mutação:** 30%, aplicada para manter a variabilidade genética.
* **2-opt Local Search:** Otimização refinada de sub-rotas habilitada com cadência de 1 geração, aplicada nos 10 melhores indivíduos de cada iteração para eliminar cruzamentos geográficos.

#### 📊 Resultados
Ao final da execução, o sistema deduplica **todo** o frente não dominado (rank 0), calcula globalmente o melhor em distância, o melhor em prioridade e (quando há candidatos livres) o mais equilibrado segundo `balance_metric`, e persiste **no máximo três** soluções rotuladas (`distancia`, `prioridade`, `equilibrada` e/ou `ambos`).

---
## 🚛 TPS — Transportation Problem Solver (Motor de Roteirização)

O sistema resolve o **mTSP (Multiple Traveling Salesmen Problem)** integrando restrições logísticas reais através do motor especializado **TPS**. Diferente de um TSP clássico, esta implementação garante o uso eficiente da frota, respeitando rigorosamente as limitações físicas de cada veículo e a geometria das rotas.

### 🧩 Giant-Tour Encoding com Delimitadores

A representação do cromossomo é o coração da inteligência operacional do projeto. Em vez de listas separadas por veículo, utilizamos um **Grande Tour Unificado**:

* **Estrutura:** O cromossomo é uma permutação global de todas as paradas intercalada com tokens de **Delimitadores** (ou Separadores).
* **Dinamismo:** Através da `hybrid_mutation_delimiter`, o algoritmo move esses delimitadores para a esquerda ou direita, alterando a atribuição de carga entre veículos vizinhos sem quebrar a sequência lógica de visitas.
* **Decodificação:** Durante a leitura do tour, o sistema valida os limites de cada "fatia". Se um delimitador for movido e sobrecarregar um veículo, a função de fitness aplica uma penalidade severa baseada no `TPSConfig`.

### ⚙️ Configuração Dinâmica e Fitness (`TPSConfig`)

O comportamento do motor é regido por uma função de fitness multiobjetivo, cujos pesos e parâmetros são centralizados na classe `TPSConfig`. Isso permite o ajuste fino do "comportamento" da IA:

| Penalidade (Peso) | Valor | Descrição |
| :--- |:------| :--- |
| **Capacidade** | 50.0  | **Hard Constraint**: Punição máxima para estouro de peso (`capacidade_kg`) ou volume (`volume_m3`). |
| **Prioridade** | 30.0  | Punição por erro de sequenciamento (ex: entregar item urgente após um comum). |
| **Distância** | 10.0  | Custo direto por quilômetro percorrido, incentivando rotas curtas. |
| **Ociosidade** | 5.0   | Penaliza veículos subutilizados, forçando a consolidação de carga em menos veículos se necessário. |
| **Balanceamento** | 2.0   | Busca equilibrar a quilometragem total entre os veículos ativos da frota. |

### 🧬 Estratégias Híbridas de Evolução

O TPS opera em modo **Hybrid**, combinando o melhor de várias heurísticas para evitar estagnação em mínimos locais:

* **Inicialização Híbrida (Geração 0):** A população não é puramente aleatória. É composta por **40% Nearest Neighbor**, **40% Convex Hull** (geometria externa) e **20% Random** (diversidade).
* **Distribuição por Baldes (Bin Packing):** No início da rota, os insumos são distribuídos respeitando a capacidade residual. Se um item não cabe no veículo preferencial, ele é realocado para o balde com maior espaço disponível (`min(peso_acum)`).
* **Crossover Híbrido:** Utiliza uma combinação de **OX (Order Crossover)**, **Cluster Crossover** e **BRI (Best Route Insertion)** com 60% de probabilidade, focando em preservar as melhores sub-rotas encontradas.
* **Mutação Multimodal:** Aplica simultaneamente **Swap**, **Inversion**, **Relocation** (mover insumo entre veículos) e **Delimiter Mutation** (redefinir tamanhos das rotas movendo separadores).
* **Refinamento 2-opt Local Search:** Uma busca local limpa as rotas individuais para eliminar cruzamentos geográficos e otimizar o sequenciamento final de cada veículo.

---

## 🗺️ Editor de coordenadas dos insumos (HTML)

[`scripts/insumos_map_editor.html`](scripts/insumos_map_editor.html) — mapa (Leaflet + OpenStreetMap) para ver/editar lat/lon de [`data/insumos.csv`](data/insumos.csv): filtro por cidade, marcadores arrastáveis, detalhes ao clicar e texto CSV completo para copiar.

Carregue o arquivo pelo seletor *CSV* ou, para o botão HTTP, rode `python -m http.server` na **raiz do repo** e abra `http://localhost:PORT/scripts/insumos_map_editor.html`.

O editor **não** altera o arquivo CSV. Você deverá copiar a saída e colar manualmente caso deseje.

Você também pode apagar `data/optimizer.db` e iniciar a aplicação novamente para fazer carregar a lista de insumos atualizados - mas fique atento pois irá perder o histórico de execuções.

---

## Benchmark de desempenho (NSGA-II vs TPS)

O script [`scripts/benchmark.py`](scripts/benchmark.py) executa os dois algoritmos (`run_nsga2_optimization` e `run_tps_optimization`) sobre os mesmos cenários, repetindo cada combinação várias vezes e gravando métricas em CSV para análise (ex.: Jupyter / pandas).

### Como executar

Na raiz do repositório, com o venv ativado e `PYTHONPATH` apontando para o projeto:

```bash
PYTHONPATH=. python scripts/benchmark.py
PYTHONPATH=. python scripts/benchmark.py --runs 5
PYTHONPATH=. python scripts/benchmark.py --parallel
PYTHONPATH=. python scripts/benchmark.py --runs 1 --parallel --verbose
```

### Cenários (fixos no script)

Antes de rodar, o programa carrega e valida a capacidade da frota e imprime uma tabela com todos os cenários únicos. O grid é:

* **Cidades:** `sao_paulo` e `florianopolis` (insumos de [`data/insumos.csv`](data/insumos.csv))
* **Frota:** 3, 6 ou 10 veículos (primeiras linhas de [`data/vehicles.csv`](data/vehicles.csv))
* **Orçamento do GA:** `(population_size, n_generations)` em `(150, 300)`, `(250, 600)`, `(400, 1000)`
* **Algoritmos:** NSGA-II e TPS para cada combinação acima

Se peso ou volume total dos insumos exceder ~95% da soma das capacidades da frota escolhida, o script remove insumos (menor urgência primeiro) até ficar dentro do limite; a coluna `n_stops` na tabela mostra o tamanho final e, quando houver, `(trimmed X→Y)`.

### Opções de linha de comando

| Opção | Efeito |
| :--- | :--- |
| `--runs N` | Repetições por cenário (padrão: `10`). Total de execuções = 36 cenários únicos × `N` × 2 algoritmos. |
| `--parallel` | Usa um pool de processos (até `os.cpu_count()` tarefas em andamento). Mais rápido; `wall_time_s` no CSV fica menos confiável por compartilhamento de CPU. O nome do arquivo de saída termina em `_parallel`. |
| `--verbose` | Mostra logs por geração dos motores NSGA-II e TPS (ocultos por padrão). |

Em modo interativo (TTY), digite **`p` + Enter** para solicitar pausa: execuções já enviadas ao pool terminam antes da CPU ficar ociosa; o script informa progresso (feito/em fila/total). **`p` + Enter** de novo retoma.

### Arquivos de saída

Os resultados vão para `results/benchmark_YYYYMMDD_HHMMSS_sequential.csv` ou `..._parallel.csv`. Cada linha é uma solução retornada por um algoritmo (NSGA-II pode gerar até três arquétipos; TPS uma), com colunas como `algorithm`, `city`, `n_stops`, `n_vehicles`, `population_size`, `n_generations`, `run_id`, `wall_time_s`, `fitness_*`, custo/tempo, percentis de entrega P1, etc. O arquivo é escrito de forma incremental (flush após cada execução).

> A pasta `results/` está no `.gitignore`; os CSVs não sobem no repositório por padrão.

---

## 🎮 Visualizadores Pygame

O projeto conta com ferramentas gráficas para monitoramento em tempo real da evolução dos algoritmos, permitindo visualizar a formação das rotas e a convergência das funções de fitness.

### 🍎 Dependências de sistema (macOS)
Caso utilize macOS, instale as bibliotecas base do SDL via Homebrew:

```bash
brew install sdl2 sdl2_image sdl2_mixer sdl2_ttf pkg-config
```

### 📦 Instalação das Dependências Python

```bash
pip install -e ".[gui]"
```

---

### 🚛 Visualizador TPS Multi-Vehicle (tps_multi_visualizer.py)
Este é o visualizador mais recente, focado no motor **TPS (Transportation Problem Solver)** com suporte a múltiplos veículos e restrições de carga.

```bash
python scripts/tps_multi_visualizer.py
```

**Recursos em Tempo Real:**
* **Mapa Dinâmico:** Renderização das rotas coloridas por veículo.
* **Sidebar de Telemetria:** Exibe o score detalhado (Distância, Penalidade de Prioridade, Capacidade e Ociosidade).
* **Gráficos de Convergência:** Histórico das últimas gerações para acompanhar a evolução do algoritmo.
* **Impact Bar:** Indicador visual da proporção de impacto de cada penalidade no fitness total.

---

### 🧬 Visualizador NSGA-II Multi-Objetivo (nsga2_visualizer.py)
Utilizado para monitorar a formação da **Fronteira de Pareto** e a diversidade da população.

```bash
python scripts/nsga2_visualizer.py
```

**Recursos Específicos:**
* **Scatter Plot de Pareto:** Visualização de toda a população e destaque para as soluções não-dominadas.
* **Seleção de Indivíduos:** Clique em qualquer ponto do gráfico de dispersão para visualizar instantaneamente aquela configuração de rota no mapa.
* **Modos de Visualização:** Alternância rápida entre os extremos do fronte (Menor Distância vs. Menor Penalidade).

---

### ⌨️ Controles Comuns (Pygame)

| Tecla | Ação |
| :--- | :--- |
| **P** | Pausar / Retomar a evolução |
| **→** | Avançar apenas uma geração (quando pausado) |
| **1** | Exibir indivíduo com menor distância (NSGA-II) |
| **2** | Exibir indivíduo com menor penalidade de prioridade (NSGA-II) |
| **3** | Exibir indivíduo equilibrado (Joelho da curva) |
| **S** | Alternar exibição de overlays/informações extras |
| **Q / ESC** | Sair do visualizador |
| **Clique** | No NSGA-II, seleciona um indivíduo específico do gráfico para análise |

---

### 🕰️ Visualizador GA Legado (pygame_visualizer.py)
Destinado a testes de base com o algoritmo genético original para um único veículo.

```bash
python scripts/pygame_visualizer.py
```
---