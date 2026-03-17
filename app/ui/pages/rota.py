import os

import pandas as pd
import pydeck as pdk
import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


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


def otimizar_entrega(data: dict) -> dict:
    resp = requests.post(f"{BACKEND_URL}/entregas/otimizar", json=data, timeout=300)
    resp.raise_for_status()
    return resp.json()


def _build_map(rotas: list[dict], insumo_map: dict[int, dict]) -> pdk.Deck:
    """Constrói mapa pydeck com PathLayer e ScatterplotLayer."""
    # Cores por prioridade
    prio_colors = {1: [220, 50, 30], 2: [240, 180, 30], 3: [100, 180, 80]}

    path_data = []
    scatter_data = []

    for rota in rotas:
        coords = rota["coordenadas"]
        path_points = [[c[1], c[0]] for c in coords]  # pydeck usa [lon, lat]
        path_data.append({"path": path_points})

        # Pontos de entrega (exclui origin no início e fim)
        for insumo_id in rota["insumo_ids_ordenados"]:
            ins = insumo_map.get(insumo_id, {})
            prio = ins.get("prioridade", 3)
            scatter_data.append({
                "position": [ins.get("longitude", 0), ins.get("latitude", 0)],
                "color": prio_colors.get(prio, [100, 100, 100]),
                "radius": 120,
                "tooltip": f"{ins.get('remedio', '?')} (P{prio})",
            })

    # Origin (azul)
    if path_data and path_data[0]["path"]:
        origin_lon, origin_lat = path_data[0]["path"][0]
        scatter_data.append({
            "position": [origin_lon, origin_lat],
            "color": [0, 100, 255],
            "radius": 180,
            "tooltip": "Origem",
        })

    view_state = pdk.ViewState(
        latitude=scatter_data[0]["position"][1] if scatter_data else -23.55,
        longitude=scatter_data[0]["position"][0] if scatter_data else -46.63,
        zoom=11,
        pitch=0,
    )

    layers = [
        pdk.Layer(
            "PathLayer",
            data=path_data,
            get_path="path",
            get_color=[30, 100, 220],
            width_min_pixels=3,
            get_width=5,
        ),
        pdk.Layer(
            "ScatterplotLayer",
            data=scatter_data,
            get_position="position",
            get_fill_color="color",
            get_radius="radius",
            pickable=True,
        ),
    ]

    return pdk.Deck(layers=layers, initial_view_state=view_state, tooltip={"text": "{tooltip}"})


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
insumo_options = {f"{i['id']} — {i['remedio']}": i["id"] for i in insumos}

selected_veiculos = st.multiselect(
    "Selecionar 1 ou mais veículos",
    options=list(veiculo_options.keys()),
)

selected_insumos = st.multiselect(
    "Selecionar 1 ou mais insumos",
    options=list(insumo_options.keys()),
)

if st.button("Criar rota", type="primary", disabled=st.session_state.get("_optimizing", False)):
    if not selected_veiculos:
        st.error("Selecione ao menos 1 veículo.")
    elif not selected_insumos:
        st.error("Selecione ao menos 1 insumo.")
    else:
        payload = {
            "veiculo_ids": [veiculo_options[v] for v in selected_veiculos],
            "insumo_ids": [insumo_options[i] for i in selected_insumos],
        }
        st.session_state["_optimizing"] = True
        try:
            with st.spinner("Executando algoritmo genético (1000 gerações por veículo)… Aguarde."):
                result = otimizar_entrega(payload)
            st.session_state["optimization_result"] = result
            st.session_state["_optimizing"] = False
            st.cache_data.clear()
            st.success(f"Entrega #{result['entrega']['id']} criada — {len(result['rotas'])} rotas geradas!")
        except requests.RequestException as e:
            st.session_state["_optimizing"] = False
            st.error(f"Erro ao otimizar: {e}")

# Exibir resultados
result = st.session_state.get("optimization_result")
if result:
    st.divider()
    st.subheader("Rotas otimizadas")

    rotas = result["rotas"]
    # Agrupar por veiculo_id
    rotas_by_veiculo: dict[int, list[dict]] = {}
    for r in rotas:
        rotas_by_veiculo.setdefault(r["veiculo_id"], []).append(r)

    for vid, v_rotas in sorted(rotas_by_veiculo.items()):
        v_rotas_sorted = sorted(v_rotas, key=lambda r: r["ranking"])
        placa = veiculo_map.get(vid, {}).get("placa", f"ID {vid}")
        with st.expander(f"🚚 Veículo {placa}", expanded=True):
            rota_labels = []
            for r in v_rotas_sorted:
                star = "⭐ " if r["ranking"] == 1 else ""
                label = f"{star}Rota {r['ranking']} — {r['distancia_total_km']:.1f} km — fitness: {r['fitness']:.4f}"
                rota_labels.append(label)

            selected_idx = st.radio(
                "Selecione uma rota",
                options=range(len(rota_labels)),
                format_func=lambda i, labels=rota_labels: labels[i],
                key=f"rota_radio_{vid}",
            )

            selected_rota = v_rotas_sorted[selected_idx]

            # Mapa
            deck = _build_map([selected_rota], insumo_map)
            st.pydeck_chart(deck)

            # Tabela de insumos na ordem da rota
            rows = []
            for order, iid in enumerate(selected_rota["insumo_ids_ordenados"], start=1):
                ins = insumo_map.get(iid, {})
                rows.append({
                    "Ordem": order,
                    "Remédio": ins.get("remedio", "?"),
                    "Prioridade": ins.get("prioridade", "?"),
                    "Latitude": ins.get("latitude", "?"),
                    "Longitude": ins.get("longitude", "?"),
                })
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
