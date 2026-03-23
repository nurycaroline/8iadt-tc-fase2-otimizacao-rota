import os
import time
from datetime import date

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


st.header("Criar Entrega")
st.write("Selecione veículos e insumos para gerar rotas otimizadas via algoritmo genético.")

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

veiculo_options = {f"{v['id']} — {v['placa']}": v["id"] for v in veiculos}

selected_veiculos = st.multiselect(
    "Selecionar 1 ou mais veículos",
    options=list(veiculo_options.keys()),
)

cidade_origem = st.selectbox(
    "Cidade de origem",
    options=CIDADES_ORIGEM,
)

insumos_filtrados = insumos
insumo_options = {
    f"{i['id']} — {i['remedio']} — {(i.get('cidade') or 'sem_cidade').strip().lower()}": i["id"]
    for i in insumos_filtrados
}
st.caption(f"{len(insumos_filtrados)} insumo(s) disponível(is).")

selected_insumos_count = len(st.session_state.get("selected_insumos_rota", []))

selected_insumos = st.multiselect(
    f"Selecionar 1 ou mais insumos ({selected_insumos_count} selecionado(s))",
    options=list(insumo_options.keys()),
    key="selected_insumos_rota",
)

data_programada = st.date_input("Data programada", value=date.today())

if st.button(
    "Criar plano de entrega",
    type="primary",
    disabled=st.session_state.get("_optimizing", False),
):
    if not selected_veiculos:
        st.error("Selecione ao menos 1 veículo.")
    elif not selected_insumos:
        st.error("Selecione ao menos 1 insumo.")
    else:
        payload = {
            "veiculo_ids": [veiculo_options[v] for v in selected_veiculos],
            "insumo_ids": [insumo_options[i] for i in selected_insumos],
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
    st.warning(
        f"⚠️ Já existe uma roteirização programada para **{pending['data_programada']}**. "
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
