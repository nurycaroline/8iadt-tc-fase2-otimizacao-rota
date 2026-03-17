import os

import pandas as pd
import pydeck as pdk
import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


def get_entregas() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/entregas/", timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_rotas_entrega(entrega_id: int) -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/entregas/{entrega_id}/rotas", timeout=10)
    resp.raise_for_status()
    return resp.json()


def delete_entrega(entrega_id: int) -> bool:
    resp = requests.delete(f"{BACKEND_URL}/entregas/{entrega_id}", timeout=10)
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


def _build_map(rota: dict, insumo_map: dict[int, dict]) -> pdk.Deck:
    """Constrói mapa pydeck para uma rota."""
    prio_colors = {1: [220, 50, 30], 2: [240, 180, 30], 3: [100, 180, 80]}

    coords = rota["coordenadas"]
    path_points = [[c[1], c[0]] for c in coords]

    scatter_data = []
    for iid in rota["insumo_ids_ordenados"]:
        ins = insumo_map.get(iid, {})
        prio = ins.get("prioridade", 3)
        scatter_data.append({
            "position": [ins.get("longitude", 0), ins.get("latitude", 0)],
            "color": prio_colors.get(prio, [100, 100, 100]),
            "radius": 120,
            "tooltip": f"{ins.get('remedio', '?')} (P{prio})",
        })

    # Origem
    if path_points:
        scatter_data.append({
            "position": path_points[0],
            "color": [0, 100, 255],
            "radius": 180,
            "tooltip": "Origem",
        })

    view_state = pdk.ViewState(
        latitude=scatter_data[0]["position"][1] if scatter_data else -23.55,
        longitude=scatter_data[0]["position"][0] if scatter_data else -46.63,
        zoom=11,
    )

    layers = [
        pdk.Layer("PathLayer", data=[{"path": path_points}], get_path="path",
                  get_color=[30, 100, 220], width_min_pixels=3, get_width=5),
        pdk.Layer("ScatterplotLayer", data=scatter_data, get_position="position",
                  get_fill_color="color", get_radius="radius", pickable=True),
    ]

    return pdk.Deck(layers=layers, initial_view_state=view_state, tooltip={"text": "{tooltip}"})


def _render_rotas_modal(entrega_id: int, rotas: list[dict], insumo_map: dict[int, dict], veiculo_map: dict[int, dict]):
    """Renderiza o conteúdo do modal de rotas de uma entrega."""
    if not rotas:
        st.info("Nenhuma rota otimizada para esta entrega.")
        return

    rotas_by_veiculo: dict[int, list[dict]] = {}
    for r in rotas:
        rotas_by_veiculo.setdefault(r["veiculo_id"], []).append(r)

    for vid, v_rotas in sorted(rotas_by_veiculo.items()):
        v_rotas_sorted = sorted(v_rotas, key=lambda r: r["ranking"])
        placa = veiculo_map.get(vid, {}).get("placa", f"ID {vid}")
        with st.expander(f"🚚 Veículo {placa}", expanded=False):
            for r in v_rotas_sorted:
                star = "⭐ " if r["ranking"] == 1 else ""
                st.markdown(
                    f"**{star}Rota {r['ranking']}** — "
                    f"{r['distancia_total_km']:.1f} km — "
                    f"fitness: {r['fitness']:.4f} — "
                    f"prioridade: {r['prioridade_fitness']:.4f}"
                )

            selected_idx = st.radio(
                "Ver no mapa",
                options=range(len(v_rotas_sorted)),
                format_func=lambda i, vr=v_rotas_sorted: f"Rota {vr[i]['ranking']}",
                key=f"modal_rota_{entrega_id}_{vid}",
            )
            sel_rota = v_rotas_sorted[selected_idx]
            deck = _build_map(sel_rota, insumo_map)
            st.pydeck_chart(deck)

            rows = []
            for order, iid in enumerate(sel_rota["insumo_ids_ordenados"], start=1):
                ins = insumo_map.get(iid, {})
                rows.append({
                    "Ordem": order,
                    "Remédio": ins.get("remedio", "?"),
                    "Prioridade": ins.get("prioridade", "?"),
                    "Latitude": ins.get("latitude", "?"),
                    "Longitude": ins.get("longitude", "?"),
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


st.header("Entregas Otimizadas")
st.subheader("Entregas criadas")

try:
    entregas = get_entregas()
except requests.RequestException as e:
    st.error(f"Erro ao carregar entregas: {e}")
    st.stop()

if not entregas:
    st.info("Nenhuma entrega criada.")
else:
    # Carregar dados auxiliares
    try:
        all_insumos = get_insumos()
        all_veiculos = get_veiculos()
    except requests.RequestException:
        all_insumos = []
        all_veiculos = []
    insumo_map = {i["id"]: i for i in all_insumos}
    veiculo_map = {v["id"]: v for v in all_veiculos}

    # Tabela com colunas de ações
    header_cols = st.columns([1, 2, 2, 2, 2, 3])
    header_cols[0].markdown("**ID**")
    header_cols[1].markdown("**Status**")
    header_cols[2].markdown("**Qtd. Veículos**")
    header_cols[3].markdown("**Qtd. Insumos**")
    header_cols[4].markdown("**Criado em**")
    header_cols[5].markdown("**Ações**")

    st.divider()

    for ent in entregas:
        cols = st.columns([1, 2, 2, 2, 2, 3])
        cols[0].write(ent["id"])
        cols[1].write(ent.get("status", "—"))
        cols[2].write(len(ent["veiculo_ids"]))

        # Quantidade de insumos
        cols[3].write(len(ent["insumo_ids"]))

        # Data de criação
        cols[4].write(ent["created_at"][:10] if ent.get("created_at") else "—")

        # Ações
        btn_col = cols[5]
        c1, c2, c3, c4 = btn_col.columns(4)

        # Botão Veículos — abre dialog
        if c1.button("🚚", key=f"veiculos_{ent['id']}"):
            st.session_state[f"show_veiculos_{ent['id']}"] = True

        # Botão Insumos — abre dialog
        if c2.button("📦", key=f"insumos_{ent['id']}"):
            st.session_state[f"show_insumos_{ent['id']}"] = True

        # Botão Visualizar rotas — expande inline
        rotas_key = f"show_rotas_{ent['id']}"
        if c3.button("👁", key=f"view_{ent['id']}"):
            st.session_state[rotas_key] = not st.session_state.get(rotas_key, False)

        # Botão Excluir
        if c4.button("🗑", key=f"del_{ent['id']}"):
            st.session_state[f"confirm_del_{ent['id']}"] = True

        # Expandir rotas inline
        if st.session_state.get(rotas_key):
            try:
                rotas = get_rotas_entrega(ent["id"])
            except requests.RequestException as exc:
                st.error(f"Erro ao carregar rotas: {exc}")
                rotas = []
            _render_rotas_modal(ent["id"], rotas, insumo_map, veiculo_map)

        # Confirmação de exclusão
        if st.session_state.get(f"confirm_del_{ent['id']}"):
            st.warning(f"Tem certeza que deseja excluir a Entrega #{ent['id']}?")
            cc1, cc2 = st.columns(2)
            if cc1.button("Sim, excluir", key=f"confirm_yes_{ent['id']}"):
                try:
                    if delete_entrega(ent["id"]):
                        st.success(f"Entrega #{ent['id']} excluída com sucesso!")
                        st.session_state.pop(f"confirm_del_{ent['id']}", None)
                        st.rerun()
                    else:
                        st.error("Erro ao excluir entrega.")
                except requests.RequestException as e:
                    st.error(f"Erro ao excluir: {e}")
            if cc2.button("Cancelar", key=f"confirm_no_{ent['id']}"):
                st.session_state.pop(f"confirm_del_{ent['id']}", None)
                st.rerun()

    # Modais de veículos e insumos
    for ent in entregas:
        if st.session_state.get(f"show_veiculos_{ent['id']}"):
            @st.dialog(f"Veículos — Entrega #{ent['id']}", width="large")
            def _show_veiculos(veiculo_ids=ent["veiculo_ids"]):
                rows = []
                for vid in veiculo_ids:
                    vei = veiculo_map.get(vid, {})
                    rows.append({
                        "ID": vid,
                        "Placa": vei.get("placa", "?"),
                        "Capacidade (kg)": vei.get("capacidade_kg", "?"),
                        "Volume (m³)": vei.get("volume_m3", "?"),
                        "Vel. Média (km/h)": vei.get("velocidade_media_kmh", "?"),
                        "Custo/km": vei.get("custo_por_km", "?"),
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            _show_veiculos()
            st.session_state.pop(f"show_veiculos_{ent['id']}", None)
            break

        if st.session_state.get(f"show_insumos_{ent['id']}"):
            @st.dialog(f"Insumos — Entrega #{ent['id']}", width="large")
            def _show_insumos(insumo_ids=ent["insumo_ids"]):
                rows = []
                for iid in insumo_ids:
                    ins = insumo_map.get(iid, {})
                    rows.append({
                        "Código": iid,
                        "Remédio": ins.get("remedio", "?"),
                        "Prioridade": ins.get("prioridade", "?"),
                        "Dias p/ Entrega": ins.get("dias_para_entrega", "?"),
                        "Latitude": ins.get("latitude", "?"),
                        "Longitude": ins.get("longitude", "?"),
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

            _show_insumos()
            st.session_state.pop(f"show_insumos_{ent['id']}", None)
            break

