import sys
from pathlib import Path

# Streamlit puts cwd on sys.path, not the repo root — pages need `import app`.
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

st.set_page_config(
    page_title="Otimização de Entregas",
    page_icon="🚚",
    layout="wide",
)

rota = st.Page("pages/rota.py", title="Criar Roteirização", icon="📦", default=True)
roteirizacao = st.Page("pages/roteirizacao.py", title="Roteirizações", icon="✅")
insumos = st.Page("pages/insumos.py", title="Cad. Insumos", icon="💊")
veiculos = st.Page("pages/veiculos.py", title="Cad. Veículos", icon="🚚")
chat = st.Page("pages/chat.py", title="Chat", icon="💬")

pg = st.navigation([rota, roteirizacao, insumos, veiculos, chat])
pg.run()
