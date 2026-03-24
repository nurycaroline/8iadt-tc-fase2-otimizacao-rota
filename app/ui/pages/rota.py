import os
import time
from datetime import date

import pandas as pd
import requests
import streamlit as st

from app.db.enums import RoteirizacaoStatus
from app.ui.components.roteirizacao import render_solution_visualization

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
CIDADES_ORIGEM = ["sao_paulo", "florianopolis", "blumenau", "curitiba"]

previous_page = st.session_state.get("_active_page")
st.session_state["_active_page"] = "rota"
if previous_page != "rota":
    st.session_state.pop("optimization_result", None)
    st.session_state.pop("_optimizing", None)
    st.session_state.pop("_job_id", None)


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


def start_otimizacao(data: dict) -> dict | None:
    """Submete a otimização. Retorna None em caso de conflito (409)."""
    resp = requests.post(f"{BACKEND_URL}/roteirizacoes/otimizar", json=data, timeout=10)
    if resp.status_code == 409:
        return None
    resp.raise_for_status()
    return resp.json()


def get_roteirizacao_detail(roteirizacao_id: int) -> dict:
    resp = requests.get(f"{BACKEND_URL}/roteirizacoes/{roteirizacao_id}", timeout=10)
    resp.raise_for_status()
    return resp.json()


def _ids_from_dataframe_selection(df: pd.DataFrame, state_key: str) -> list[int]:
    state = st.session_state.get(state_key)
    if state is None:
        return []
    sel = (
        state.get("selection")
        if isinstance(state, dict)
        else getattr(state, "selection", None)
    )
    if sel is None:
        return []
    rows = (
        sel.get("rows")
        if isinstance(sel, dict)
        else getattr(sel, "rows", [])
    )
    if not rows:
        return []
    out: list[int] = []
    for i in rows:
        if 0 <= i < len(df):
            out.append(int(df.iloc[i]["id"]))
    return out


st.header("Criar Roteirização")
st.write("Selecione veículos e insumos para gerar rotas otimizadas via algoritmo genético.")

col_data, col_cidade = st.columns(2)
with col_data:
    data_programada = st.date_input("Data programada", value=date.today())
with col_cidade:
    cidade_origem = st.selectbox(
        "Cidade de origem",
        options=CIDADES_ORIGEM,
    )

try:
    veiculos = get_veiculos()
    insumos = get_insumos()
except requests.RequestException as e:
    st.error(f"Erro ao carregar dados: {e}")
    st.stop()

if not veiculos:
    st.info("Nenhum veículo cadastrado.")
if not insumos:
    st.info("Nenhum insumo cadastrado.")

insumo_map = {i["id"]: i for i in insumos}
veiculo_map = {v["id"]: v for v in veiculos}

veiculos_df = pd.DataFrame(veiculos)
if not veiculos_df.empty:
    veiculos_df = veiculos_df[
        [
            "id",
            "placa",
            "capacidade_kg",
            "volume_m3",
            "velocidade_media_kmh",
            "custo_por_km",
        ]
    ].reset_index(drop=True)

insumos_df = pd.DataFrame(insumos)
if not insumos_df.empty:
    insumos_df = insumos_df.assign(
        peso_kg=lambda d: (d["peso_gr"].fillna(0) / 1000.0),
        cidade_exibicao=lambda d: d["cidade"].fillna("sem_cidade").str.strip().str.lower(),
    )
    insumos_df = insumos_df[
        [
            "id",
            "remedio",
            "cidade_exibicao",
            "prioridade",
            "peso_gr",
            "peso_kg",
            "volume_m3",
        ]
    ].rename(columns={"cidade_exibicao": "cidade"}).reset_index(drop=True)

KEY_DF_VEICULOS = "df_sel_veiculos_rota"
KEY_DF_INSUMOS = "df_sel_insumos_rota"
# One Streamlit dataframe key per cidade so row selection is not reused across cities.
KEY_DF_INSUMOS_CITY = f"{KEY_DF_INSUMOS}_{cidade_origem}"

if not insumos_df.empty:
    insumos_df = insumos_df[insumos_df["cidade"] == cidade_origem].reset_index(drop=True)

with st.popover("Selecionar veículos", width="stretch"):
    st.dataframe(
        veiculos_df,
        on_select="rerun",
        selection_mode="multi-row",
        key=KEY_DF_VEICULOS,
        use_container_width=True,
        hide_index=True,
        height=320,
    )

veiculo_ids_sel = _ids_from_dataframe_selection(veiculos_df, KEY_DF_VEICULOS)
nv = len(veiculo_ids_sel)
cap_total = (
    sum(veiculo_map[vid]["capacidade_kg"] for vid in veiculo_ids_sel)
    if veiculo_ids_sel
    else 0.0
)
st.caption(
    f"{nv} veículo(s) selecionado(s) | Capacidade total: {cap_total:,.0f} kg"
    if nv
    else "Nenhum veículo selecionado."
)

st.caption(
    f"{len(insumos_df)} insumo(s) disponível(is) para {cidade_origem.replace('_', ' ')}."
)

with st.popover("Selecionar insumos", width="stretch"):
    st.dataframe(
        insumos_df,
        on_select="rerun",
        selection_mode="multi-row",
        key=KEY_DF_INSUMOS_CITY,
        use_container_width=True,
        hide_index=True,
        height=320,
    )

insumo_ids_sel = _ids_from_dataframe_selection(insumos_df, KEY_DF_INSUMOS_CITY)
ni = len(insumo_ids_sel)
peso_total_kg = (
    sum((insumo_map[iid].get("peso_gr") or 0) for iid in insumo_ids_sel) / 1000.0
    if insumo_ids_sel
    else 0.0
)
st.caption(
    f"{ni} insumo(s) selecionado(s) | Peso total: {peso_total_kg:,.2f} kg"
    if ni
    else "Nenhum insumo selecionado."
)

if st.button(
    "Criar plano de entrega",
    type="primary",
    disabled=st.session_state.get("_optimizing", False),
):
    if not veiculo_ids_sel:
        st.error("Selecione ao menos 1 veículo.")
    elif not insumo_ids_sel:
        st.error("Selecione ao menos 1 insumo.")
    else:
        payload = {
            "veiculo_ids": veiculo_ids_sel,
            "insumo_ids": insumo_ids_sel,
            "data_programada": data_programada.isoformat(),
            "cidade_origem": cidade_origem,
        }
        st.session_state.pop("_confirm_substituicao", None)
        st.session_state.pop("_pending_payload", None)
        try:
            summary = start_otimizacao(payload)
            if summary is None:
                st.session_state["_confirm_substituicao"] = True
                st.session_state["_pending_payload"] = payload
            else:
                st.session_state["_job_id"] = summary["id"]
                st.session_state["_optimizing"] = True
                st.rerun()
        except requests.RequestException as e:
            st.error(f"Erro ao iniciar otimização: {e}")

if st.session_state.get("_optimizing") and st.session_state.get("_job_id"):
    job_id = st.session_state["_job_id"]
    with st.spinner("Executando NSGA-II e TSP… Aguarde."):
        while True:
            detail = get_roteirizacao_detail(job_id)
            status = detail.get("status")
            if status == RoteirizacaoStatus.CONCLUIDA:
                st.session_state["optimization_result"] = detail
                st.session_state.pop("_optimizing", None)
                st.session_state.pop("_job_id", None)
                st.cache_data.clear()
                n_sol = len(detail.get("solucoes") or [])
                n_rot = sum(
                    len(s.get("roteiros") or []) for s in (detail.get("solucoes") or [])
                )
                st.session_state["_opt_success_msg"] = (
                    f"Roteirização #{detail['id']} criada — {n_sol} soluções, {n_rot} roteiros!"
                )
                st.rerun()
            if status == RoteirizacaoStatus.FALHA:
                st.error(detail.get("error_message") or "Otimização falhou.")
                st.session_state.pop("_optimizing", None)
                st.session_state.pop("_job_id", None)
                break
            time.sleep(2)

if msg := st.session_state.pop("_opt_success_msg", None):
    st.success(msg)

if st.session_state.get("_confirm_substituicao"):
    pending = st.session_state["_pending_payload"]
    cidade_label = pending["cidade_origem"].replace("_", " ")
    st.warning(
        f"⚠️ Já existe uma roteirização para **{cidade_label}** em **{pending['data_programada']}**. "
        "Deseja substituí-la?"
    )
    col_sim, col_nao = st.columns(2)
    with col_sim:
        if st.button("Sim, substituir", type="primary"):
            payload_sub = {**pending, "forcar_substituicao": True}
            st.session_state.pop("_confirm_substituicao", None)
            st.session_state.pop("_pending_payload", None)
            try:
                summary = start_otimizacao(payload_sub)
                if summary is None:
                    st.error("Não foi possível substituir a roteirização.")
                else:
                    st.session_state["_job_id"] = summary["id"]
                    st.session_state["_optimizing"] = True
                    st.rerun()
            except requests.RequestException as e:
                st.error(f"Erro ao iniciar otimização: {e}")
    with col_nao:
        if st.button("Cancelar"):
            st.session_state.pop("_confirm_substituicao", None)
            st.session_state.pop("_pending_payload", None)
            st.rerun()

result = st.session_state.get("optimization_result")
if result:
    st.divider()
    st.subheader("Rotas otimizadas")
    st.caption(
        "Um único mapa mostra todas as rotas dos veículos selecionados (cores distintas). "
        "Use os botões abaixo para incluir ou excluir veículos no mapa."
    )
    render_solution_visualization(
        result,
        insumo_map,
        veiculo_map,
        context_key="criar_rota",
        pydeck_chart_key="pydeck_criar_rota",
    )
