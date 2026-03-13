---
applyTo: "app/ui/**"
---

# UI — Streamlit Multipage

## Stack

- Streamlit multipage
- Comunicação com API (`app/api`) via `requests`
- `pandas` para manipulação e exibição de dados tabulares

## Estrutura

- `app/ui/Home.py` — entrada principal; configura `st.set_page_config` e navegação inicial
- `app/ui/pages/` — páginas adicionais (ex.: otimização de rota, gestão de insumos, chat)
- `app/ui/components/` — componentes reutilizáveis (tabelas, formulários, cards, etc.)

## Convenções

- Interface toda em português (títulos, labels, mensagens)
- Usar `st.cache_data` para cachear chamadas à API quando apropriado
- URL da API via variável de ambiente: `os.environ.get("BACKEND_URL", "http://localhost:8000")`
- Usar `st.dataframe` para exibir tabelas de dados
- Usar `st.form` para formulários de cadastro/edição
- Usar `st.chat_input` e `st.chat_message` para interface de chat

## Comunicação com API

- Base URL configurável via `BACKEND_URL`
- Endpoints típicos:
  - `GET /insumos/` — listar insumos para tabela
  - `POST /insumos/` — criar novo insumo via formulário
  - `DELETE /insumos/{id}` — deletar insumo
  - Demais endpoints conforme rotas em `app/api/routes/`
- Tratar erros de conexão com `try/except` e exibir `st.error`

