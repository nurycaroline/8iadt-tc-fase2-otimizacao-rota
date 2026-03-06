---
applyTo: "frontend/**"
---

# Frontend — Streamlit Multipage

## Stack

- Streamlit com multipage usando `st.Page` + `st.navigation` (API moderna)
- Comunicação com backend via `requests`
- `pandas` para manipulação e exibição de dados

## Estrutura

- `app.py` — entrada principal, configura `st.set_page_config` e define navegação com 3 páginas
- `pages/rota.py` — Otimização de Rota (página padrão)
- `pages/insumos.py` — CRUD de insumos via API
- `pages/chat.py` — Chat (placeholder)

## Convenções

- Interface toda em português (títulos, labels, mensagens)
- Usar `st.cache_data` para cachear chamadas à API quando apropriado
- URL do backend via variável de ambiente: `os.environ.get("BACKEND_URL", "http://localhost:8000")`
- Usar `st.dataframe` para exibir tabelas de dados
- Usar `st.form` para formulários de cadastro
- Usar `st.chat_input` e `st.chat_message` para interface de chat
- Ícones de página: 🗺️ (rota), 💊 (insumos), 💬 (chat)

## Comunicação com Backend

- Base URL configurável via `BACKEND_URL`
- Endpoints consumidos:
  - `GET /insumos` — listar insumos para tabela
  - `POST /insumos` — criar novo insumo via formulário
  - `DELETE /insumos/{id}` — deletar insumo
- Tratar erros de conexão com `try/except` e exibir `st.error`
