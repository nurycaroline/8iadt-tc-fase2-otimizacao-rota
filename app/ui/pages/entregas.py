import os

import pandas as pd
import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


def get_entregas() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/entregas/", timeout=10)
    resp.raise_for_status()
    return resp.json()


st.header("Entregas")
st.subheader("Entregas criadas")

try:
    entregas = get_entregas()
except requests.RequestException as e:
    st.error(f"Erro ao carregar entregas: {e}")
    st.stop()

if not entregas:
    st.info("Nenhuma entrega criada.")
else:
    df = pd.DataFrame(entregas)
    if "veiculo_ids" in df.columns:
        df["veiculo_ids"] = df["veiculo_ids"].apply(lambda ids: ", ".join(str(item) for item in ids))
    if "insumo_ids" in df.columns:
        df["insumo_ids"] = df["insumo_ids"].apply(lambda ids: ", ".join(str(item) for item in ids))

    st.dataframe(df, use_container_width=True, hide_index=True)
