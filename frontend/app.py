import streamlit as st

st.set_page_config(
    page_title="Início",
    page_icon="🚚",
    layout="wide",
)

rota = st.Page("pages/rota.py", title="Início", icon="🏠", default=True)
entregas = st.Page("pages/entregas.py", title="Entregas", icon="📦")
insumos = st.Page("pages/insumos.py", title="Insumos", icon="💊")
veiculos = st.Page("pages/veiculos.py", title="Veículos", icon="🚚")
chat = st.Page("pages/chat.py", title="Chat", icon="💬")

pg = st.navigation([rota, entregas, insumos, veiculos, chat])
pg.run()
