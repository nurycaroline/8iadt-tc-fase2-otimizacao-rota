import streamlit as st

st.set_page_config(
    page_title="Otimização de Entregas",
    page_icon="🚚",
    layout="wide",
)

rota = st.Page("pages/rota.py", title="Criar Entrega", icon="📦", default=True)
entregas = st.Page("pages/entregas.py", title="Entregas Otimizadas", icon="✅")
insumos = st.Page("pages/insumos.py", title="Cad. Insumos", icon="💊")
veiculos = st.Page("pages/veiculos.py", title="Cad. Veículos", icon="🚚")
chat = st.Page("pages/chat.py", title="Chat", icon="💬")

pg = st.navigation([rota, entregas, insumos, veiculos, chat])
pg.run()
