import os

import pandas as pd
import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
st.session_state["_active_page"] = "insumos"
CIDADES_INSUMOS = ["sao_paulo", "florianopolis", "blumenau", "curitiba"]


@st.cache_data(show_spinner="Carregando insumos…")
def get_insumos() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/insumos/", timeout=10)
    resp.raise_for_status()
    return resp.json()


def create_insumo(data: dict) -> dict:
    resp = requests.post(f"{BACKEND_URL}/insumos/", json=data, timeout=10)
    resp.raise_for_status()
    return resp.json()


def delete_insumo(insumo_id: int) -> None:
    resp = requests.delete(f"{BACKEND_URL}/insumos/{insumo_id}", timeout=10)
    resp.raise_for_status()


st.header("Cadastro de Insumos")

# --- Formulário de cadastro ---
with st.form("form_insumo", clear_on_submit=True):
    st.subheader("Novo Insumo")
    col1, col2 = st.columns(2)
    with col1:
        remedio = st.text_input("Remédio")
        latitude = st.number_input("Latitude", format="%.6f", value=-23.5505)
        volume_m3 = st.number_input("Volume (m³)", min_value=0.0, format="%.6f", value=0.00016)
        prioridade = st.selectbox("Prioridade", options=[1, 2, 3])
    with col2:
        cidade = st.selectbox("Cidade", options=CIDADES_INSUMOS)
        longitude = st.number_input("Longitude", format="%.6f", value=-46.6333)
        peso_gr = st.number_input("Peso (g)", min_value=0.0, format="%.2f", value=25.0)

    submitted = st.form_submit_button("Cadastrar")
    if submitted:
        if not remedio:
            st.error("O campo Remédio é obrigatório.")
        else:
            try:
                create_insumo({
                    "remedio": remedio,
                    "latitude": latitude,
                    "longitude": longitude,
                    "prioridade": prioridade,
                    "volume_m3": volume_m3,
                    "peso_gr": peso_gr,
                    "cidade": cidade,
                })
                get_insumos.clear()
                st.success("Insumo cadastrado com sucesso!")
                st.rerun()
            except requests.RequestException as e:
                st.error(f"Erro ao cadastrar insumo: {e}")

# --- Listagem ---
st.subheader("Insumos cadastrados")

try:
    insumos = get_insumos()
except requests.RequestException as e:
    st.error(f"Erro ao carregar insumos: {e}")
    st.stop()

if not insumos:
    st.info("Nenhum insumo cadastrado.")
else:
    df = pd.DataFrame(insumos)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # --- Deletar insumo ---
    st.subheader("Remover Insumo")
    options = {f"{i['id']} — {i['remedio']}": i["id"] for i in insumos}
    selected = st.selectbox("Selecione o insumo para remover", options=list(options.keys()))
    if st.button("Remover", type="secondary"):
        st.session_state["confirm_del_insumo"] = True

    if st.session_state.get("confirm_del_insumo"):
        st.warning(f"Tem certeza que deseja remover **{selected}**?")
        cc1, cc2 = st.columns(2)
        if cc1.button("Sim, remover", type="primary", key="confirm_del_insumo_yes"):
            try:
                delete_insumo(options[selected])
                get_insumos.clear()
                st.session_state.pop("confirm_del_insumo", None)
                st.success("Insumo removido com sucesso!")
                st.rerun()
            except requests.RequestException as e:
                st.error(f"Erro ao remover insumo: {e}")
        if cc2.button("Cancelar", key="confirm_del_insumo_no"):
            st.session_state.pop("confirm_del_insumo", None)
            st.rerun()
