import os

import pandas as pd
import requests
import streamlit as st

from app.ui.components.roteirizacao import render_solution_visualization

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
st.session_state["_active_page"] = "roteirizacao"


def _format_cidade_origem(cidade: str | None) -> str:
    if not cidade:
        return "—"
    return cidade.replace("_", " ").title()


def get_roteirizacoes() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/roteirizacoes/", timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_roteirizacao_detail(roteirizacao_id: int) -> dict:
    resp = requests.get(f"{BACKEND_URL}/roteirizacoes/{roteirizacao_id}", timeout=10)
    resp.raise_for_status()
    return resp.json()


def delete_roteirizacao(roteirizacao_id: int) -> bool:
    resp = requests.delete(f"{BACKEND_URL}/roteirizacoes/{roteirizacao_id}", timeout=10)
    return resp.status_code == 204


@st.cache_data(show_spinner="Carregando insumos…")
def get_insumos() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/insumos/", timeout=10)
    resp.raise_for_status()
    return resp.json()


@st.cache_data(show_spinner="Carregando veículos…")
def get_veiculos() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/veiculos/", timeout=10)
    resp.raise_for_status()
    return resp.json()


def _render_rotas_expanded(riz_id: int, detail: dict, insumo_map: dict[int, dict], veiculo_map: dict[int, dict]):
    render_solution_visualization(
        detail,
        insumo_map,
        veiculo_map,
        context_key=f"lista_{riz_id}",
        pydeck_chart_key=f"pydeck_modal_{riz_id}",
    )


st.header("Roteirizações")
st.subheader("Criadas")

try:
    roteirizacoes = get_roteirizacoes()
except requests.RequestException as e:
    st.error(f"Erro ao carregar roteirizações: {e}")
    st.stop()

if not roteirizacoes:
    st.info("Nenhuma roteirização criada.")
else:
    try:
        all_insumos = get_insumos()
        all_veiculos = get_veiculos()
    except requests.RequestException:
        all_insumos = []
        all_veiculos = []
    insumo_map = {i["id"]: i for i in all_insumos}
    veiculo_map = {v["id"]: v for v in all_veiculos}

    header_cols = st.columns([1, 2, 2, 2, 2, 2, 2, 3])
    header_cols[0].markdown("**ID**")
    header_cols[1].markdown("**Status**")
    header_cols[2].markdown("**Data Programada**")
    header_cols[3].markdown("**Cidade de origem**")
    header_cols[4].markdown("**Qtd. Veículos**")
    header_cols[5].markdown("**Qtd. Insumos**")
    header_cols[6].markdown("**Criado em**")
    header_cols[7].markdown("**Ações**")

    st.divider()

    for riz in roteirizacoes:
        cols = st.columns([1, 2, 2, 2, 2, 2, 2, 3])
        cols[0].write(riz["id"])
        cols[1].write(riz.get("status", "—"))
        cols[2].write(riz.get("data_programada") or "—")
        cols[3].write(_format_cidade_origem(riz.get("cidade_origem")))
        cols[4].write(len(riz["veiculo_ids"]))
        cols[5].write(len(riz["insumo_ids"]))
        cols[6].write(riz["created_at"][:10] if riz.get("created_at") else "—")

        btn_col = cols[7]
        c1, c2, c3, c4 = btn_col.columns(4)

        if c1.button("🚚", key=f"veiculos_{riz['id']}"):
            st.session_state[f"show_veiculos_{riz['id']}"] = True

        if c2.button("📦", key=f"insumos_{riz['id']}"):
            st.session_state[f"show_insumos_{riz['id']}"] = True

        rotas_key = f"show_rotas_{riz['id']}"
        if c3.button("👁", key=f"view_{riz['id']}"):
            st.session_state[rotas_key] = not st.session_state.get(rotas_key, False)

        if c4.button("🗑", key=f"del_{riz['id']}"):
            st.session_state[f"confirm_del_{riz['id']}"] = True

        if st.session_state.get(rotas_key):
            try:
                detail = get_roteirizacao_detail(riz["id"])
            except requests.RequestException as exc:
                st.error(f"Erro ao carregar detalhe: {exc}")
                detail = {}
            with st.container(border=True):
                _render_rotas_expanded(riz["id"], detail, insumo_map, veiculo_map)

        if st.session_state.get(f"confirm_del_{riz['id']}"):
            st.warning(f"Tem certeza que deseja excluir a roteirização #{riz['id']}?")
            cc1, cc2 = st.columns(2)
            if cc1.button("Sim, excluir", key=f"confirm_yes_{riz['id']}"):
                try:
                    if delete_roteirizacao(riz["id"]):
                        st.success(f"Roteirização #{riz['id']} excluída com sucesso!")
                        st.session_state.pop(f"confirm_del_{riz['id']}", None)
                        st.rerun()
                    else:
                        st.error("Erro ao excluir.")
                except requests.RequestException as e:
                    st.error(f"Erro ao excluir: {e}")
            if cc2.button("Cancelar", key=f"confirm_no_{riz['id']}"):
                st.session_state.pop(f"confirm_del_{riz['id']}", None)
                st.rerun()

    for riz in roteirizacoes:
        if st.session_state.get(f"show_veiculos_{riz['id']}"):
            @st.dialog(f"Veículos — Roteirização #{riz['id']}", width="large")
            def _show_veiculos(veiculo_ids=riz["veiculo_ids"]):
                rows = []
                for vid in veiculo_ids:
                    vei = veiculo_map.get(vid, {})
                    rows.append(
                        {
                            "ID": vid,
                            "Placa": vei.get("placa", "?"),
                            "Capacidade (kg)": vei.get("capacidade_kg", "?"),
                            "Volume (m³)": vei.get("volume_m3", "?"),
                            "Vel. Média (km/h)": vei.get("velocidade_media_kmh", "?"),
                            "Custo/km": vei.get("custo_por_km", "?"),
                        }
                    )
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            _show_veiculos()
            st.session_state.pop(f"show_veiculos_{riz['id']}", None)
            break

        if st.session_state.get(f"show_insumos_{riz['id']}"):
            @st.dialog(f"Insumos — Roteirização #{riz['id']}", width="large")
            def _show_insumos(insumo_ids=riz["insumo_ids"]):
                rows = []
                for iid in insumo_ids:
                    ins = insumo_map.get(iid, {})
                    rows.append(
                        {
                            "Código": iid,
                            "Remédio": ins.get("remedio", "?"),
                            "Prioridade": ins.get("prioridade", "?"),
                            "Latitude": ins.get("latitude", "?"),
                            "Longitude": ins.get("longitude", "?"),
                        }
                    )
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            _show_insumos()
            st.session_state.pop(f"show_insumos_{riz['id']}", None)
            break
