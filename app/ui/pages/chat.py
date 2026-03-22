import os

import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
st.session_state["_active_page"] = "chat"


def gerar_resposta_chat(
    message: str,
    history: list[dict[str, str]] | None = None,
) -> str:
    """Chama o endpoint do backend. Envia a pergunta atual + histórico (mensagens anteriores)."""
    payload: dict = {"message": message}
    if history:
        payload["history"] = history
    resp = requests.post(
        f"{BACKEND_URL}/chat",
        json=payload,
        timeout=60,
    )
    if not resp.ok:
        try:
            payload = resp.json()
            detail = payload.get("detail") or payload.get("message") or str(payload)
        except ValueError:
            detail = resp.text
        raise ValueError(detail)

    data = resp.json()
    return data["reply"]


def _init_chat_session_state() -> None:
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": (
                    "Olá! Sou seu assistente de otimização de rotas para distribuição hospitalar. \n\n"
                    "Posso responder perguntas, gerar relatórios, criar instruções de rota para motoristas "
                    "e sugerir melhorias para reduzir atrasos e aumentar a eficiência."
                ),
            }
        ]


st.header("Chat")
_init_chat_session_state()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

with st.form("chat_form", clear_on_submit=True):
    st.text_input(
        "Mensagem",
        key="chat_draft",
        placeholder="Digite sua mensagem...",
        label_visibility="collapsed",
    )
    submitted = st.form_submit_button("Enviar")

if submitted:
    prompt = (st.session_state.get("chat_draft") or "").strip()
    if prompt:
        history_for_api = [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.messages
            if (m.get("content") or "").strip()
        ]
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Pensando..."):
                try:
                    response = gerar_resposta_chat(prompt, history=history_for_api)
                except requests.RequestException as e:
                    response = f"Erro ao chamar o backend do chat: {e}"
                except (ValueError, KeyError) as e:
                    response = str(e)
                st.markdown(response)

        st.session_state.messages.append({"role": "assistant", "content": response})
        st.rerun()
