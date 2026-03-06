import streamlit as st

st.set_page_config(
    page_title="Otimização de Rota",
    page_icon="🚚",
    layout="wide",
)

rota = st.Page("pages/rota.py", title="Otimização de Rota", icon="🗺️", default=True)
insumos = st.Page("pages/insumos.py", title="Insumos", icon="💊")
chat = st.Page("pages/chat.py", title="Chat", icon="💬")

pg = st.navigation([rota, insumos, chat])
pg.run()
