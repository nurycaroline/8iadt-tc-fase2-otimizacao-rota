import os

import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


@st.cache_data(show_spinner="Carregando veículos…")
def get_veiculos() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/veiculos/", timeout=10)
    resp.raise_for_status()
    return resp.json()


@st.cache_data(show_spinner="Carregando insumos…")
def get_insumos() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/insumos/", timeout=10)
    resp.raise_for_status()
    return resp.json()


def create_entrega(data: dict) -> dict:
    resp = requests.post(f"{BACKEND_URL}/entregas/", json=data, timeout=10)
    resp.raise_for_status()
    return resp.json()


st.header("Início")
st.write("Selecione veículos e insumos para gerar uma entrega.")

try:
    veiculos = get_veiculos()
    insumos = get_insumos()
except requests.RequestException as e:
    st.error(f"Erro ao carregar dados para entrega: {e}")
    st.stop()

if not veiculos:
    st.info("Nenhum veículo cadastrado.")
if not insumos:
    st.info("Nenhum insumo cadastrado.")

veiculo_options = {f"{v['id']} — {v['placa']}": v["id"] for v in veiculos}
insumo_options = {f"{i['id']} — {i['remedio']}": i["id"] for i in insumos}

selected_veiculos = st.multiselect(
    "Selecionar 1 ou mais veículos",
    options=list(veiculo_options.keys()),
)

selected_insumos = st.multiselect(
    "Selecionar 1 ou mais insumos",
    options=list(insumo_options.keys()),
)

if st.button("Criar rota", type="primary"):
    if not selected_veiculos:
        st.error("Selecione ao menos 1 veículo.")
    elif not selected_insumos:
        st.error("Selecione ao menos 1 insumo.")
    else:
        payload = {
            "veiculo_ids": [veiculo_options[v] for v in selected_veiculos],
            "insumo_ids": [insumo_options[i] for i in selected_insumos],
        }
        try:
            entrega = create_entrega(payload)
            st.cache_data.clear()
            st.success(f"Entrega criada com sucesso! ID: {entrega['id']}")
        except requests.RequestException as e:
            st.error(f"Erro ao criar entrega: {e}")
