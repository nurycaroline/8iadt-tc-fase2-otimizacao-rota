import os

import requests
import streamlit as st

from app.ui.components.roteirizacao import render_chat_map_payload

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
st.session_state["_active_page"] = "chat"


def gerar_resposta_chat(
    message: str,
    history: list[dict[str, str]] | None = None,
) -> tuple[str, dict | None]:
    """Chama o endpoint do backend. Retorna (texto, map_payload opcional para PyDeck)."""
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
    reply = data["reply"]
    mp = data.get("map_payload")
    if not isinstance(mp, dict) or not mp.get("layers"):
        mp = None
    return reply, mp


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

for i, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
    # PyDeck não renderiza de forma confiável *dentro* de st.chat_message (iframe).
    if msg["role"] == "assistant":
        mp = msg.get("map_payload")
        if isinstance(mp, dict) and mp.get("layers"):
            try:
                with st.container(border=True):
                    render_chat_map_payload(mp, key_prefix=f"hist_{i}")
            except Exception as e:
                st.warning(f"Não foi possível exibir o mapa: {e}")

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

        with st.spinner("Pensando..."):
            try:
                response, map_payload = gerar_resposta_chat(prompt, history=history_for_api)
            except requests.RequestException as e:
                response, map_payload = f"Erro ao chamar o backend do chat: {e}", None
            except (ValueError, KeyError) as e:
                response, map_payload = str(e), None

        with st.chat_message("assistant"):
            st.markdown(response)

        if isinstance(map_payload, dict) and map_payload.get("layers"):
            try:
                with st.container(border=True):
                    render_chat_map_payload(
                        map_payload,
                        key_prefix=f"hist_{len(st.session_state.messages)}",
                    )
            except Exception as e:
                st.warning(f"Não foi possível exibir o mapa: {e}")

        mp_save = map_payload if isinstance(map_payload, dict) and map_payload.get("layers") else None
        st.session_state.messages.append(
            {"role": "assistant", "content": response, "map_payload": mp_save}
        )
        st.rerun()
