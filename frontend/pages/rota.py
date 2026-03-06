import os

import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.header("Otimização de Rota")
st.info("Implementação futura — visualização do algoritmo genético")

@st.cache_data
def fetch_insumos():
    resp = requests.get(f"{BACKEND_URL}/insumos/", timeout=10)
    resp.raise_for_status()
    return resp.json()

# Preview: mapa com coordenadas dos insumos
try:
    insumos = fetch_insumos()
    if insumos:
        coords = [{"lat": i["latitude"], "lon": i["longitude"]} for i in insumos]
        st.subheader("Pontos de entrega")
        st.map(coords)
    else:
        st.warning("Nenhum insumo cadastrado para exibir no mapa.")
except requests.RequestException:
    st.warning("Não foi possível conectar ao backend para carregar os pontos de entrega.")
