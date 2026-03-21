import os

import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
st.session_state["_active_page"] = "chat"


def gerar_resposta_chat(message: str) -> str:
    """Chama o endpoint do backend para obter resposta do LLM."""
    resp = requests.post(
        f"{BACKEND_URL}/chat",
        json={"message": message},
        timeout=60,
    )
    if not resp.ok:
        # Extrai o detail do FastAPI quando falhar (ex.: env de LLM ausente).
        try:
            payload = resp.json()
            detail = payload.get("detail") or payload.get("message") or str(payload)
        except ValueError:
            detail = resp.text
        raise ValueError(detail)

    data = resp.json()
    return data["reply"]

st.header("Chat")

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

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Digite sua mensagem..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Pensando..."):
            try:
                response = gerar_resposta_chat(prompt)
            except requests.RequestException as e:
                response = f"Erro ao chamar o backend do chat: {e}"
            except (ValueError, KeyError) as e:
                # ValueError vem do backend e geralmente já traz uma mensagem útil em `detail`.
                response = str(e)
            st.markdown(response)

    st.session_state.messages.append({"role": "assistant", "content": response})
