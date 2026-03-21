"""Reusable PyDeck + tables for roteirização detail / optimization result."""

from __future__ import annotations

import pandas as pd
import pydeck as pdk
import streamlit as st

_PATH_PALETTE = [
    [30, 100, 220],
    [220, 80, 40],
    [50, 180, 80],
    [180, 60, 200],
    [240, 160, 30],
    [100, 100, 220],
]


def _coords_for_roteiro(detail: dict, roteiro: dict, insumo_map: dict[int, dict]) -> list[list[float]]:
    o_lat = detail["origem_lat"]
    o_lon = detail["origem_lon"]
    paradas = sorted(roteiro.get("paradas") or [], key=lambda p: p["sequencia"])
    coords: list[list[float]] = [[o_lat, o_lon]]
    for p in paradas:
        ins = insumo_map.get(p["insumo_id"], {})
        coords.append([ins.get("latitude", 0.0), ins.get("longitude", 0.0)])
    coords.append([o_lat, o_lon])
    return coords


def _insumo_ids_ordered(roteiro: dict) -> list[int]:
    paradas = sorted(roteiro.get("paradas") or [], key=lambda p: p["sequencia"])
    return [p["insumo_id"] for p in paradas]


def _build_map_multi_roteiros(
    detail: dict,
    roteiros: list[dict],
    insumo_map: dict[int, dict],
) -> pdk.Deck:
    """One Deck, multiple PathLayers — one WebGL context, several route colors."""
    prio_colors = {1: [220, 50, 30], 2: [240, 180, 30], 3: [100, 180, 80]}
    o_lat, o_lon = detail["origem_lat"], detail["origem_lon"]
    layers: list[pdk.Layer] = []
    scatter_by_pos: dict[tuple[float, float], dict] = {}
    path_center_lats: list[float] = []
    path_center_lons: list[float] = []

    for i, roteiro in enumerate(roteiros):
        coords = _coords_for_roteiro(detail, roteiro, insumo_map)
        path_points = [[c[1], c[0]] for c in coords]
        color = _PATH_PALETTE[i % len(_PATH_PALETTE)]
        layers.append(
            pdk.Layer(
                "PathLayer",
                data=[{"path": path_points}],
                get_path="path",
                get_color=color,
                width_min_pixels=3,
                get_width=5,
            )
        )
        if path_points:
            path_center_lats.append(sum(p[1] for p in path_points) / len(path_points))
            path_center_lons.append(sum(p[0] for p in path_points) / len(path_points))
        for iid in _insumo_ids_ordered(roteiro):
            ins = insumo_map.get(iid, {})
            lon = float(ins.get("longitude", 0))
            lat = float(ins.get("latitude", 0))
            prio = ins.get("prioridade", 3)
            key = (round(lon, 5), round(lat, 5))
            scatter_by_pos[key] = {
                "position": [lon, lat],
                "color": prio_colors.get(prio, [100, 100, 100]),
                "radius": 120,
                "tooltip": f"{ins.get('remedio', '?')} (P{prio})",
            }

    scatter_data = list(scatter_by_pos.values())
    scatter_data.append(
        {
            "position": [o_lon, o_lat],
            "color": [0, 100, 255],
            "radius": 180,
            "tooltip": "Origem",
        }
    )

    if path_center_lats:
        clat = sum(path_center_lats) / len(path_center_lats)
        clon = sum(path_center_lons) / len(path_center_lons)
    else:
        clat, clon = -23.55, -46.63

    layers.append(
        pdk.Layer(
            "ScatterplotLayer",
            data=scatter_data,
            get_position="position",
            get_fill_color="color",
            get_radius="radius",
            pickable=True,
        )
    )

    view_state = pdk.ViewState(latitude=clat, longitude=clon, zoom=11)
    return pdk.Deck(layers=layers, initial_view_state=view_state, tooltip={"text": "{tooltip}"})


def _vehicle_multiselect(
    context_key: str,
    sol_idx: int,
    vids_sorted: list[int],
    veiculo_map: dict[int, dict],
) -> list[int]:
    """Seleciona múltiplos veículos em pills para mapa/tabela."""
    sk = f"roteirizacao_vehs_{context_key}_sol{sol_idx}"
    valid = set(vids_sorted)
    if not vids_sorted:
        return []

    def _label(vid: int) -> str:
        placa = veiculo_map.get(vid, {}).get("placa", f"ID {vid}")
        return f"{placa} · #{vid}"

    picked = st.pills(
        "Veículos no mapa",
        options=vids_sorted,
        default=list(vids_sorted),
        selection_mode="multi",
        format_func=_label,
        key=sk,
    )
    return sorted(v for v in (picked or []) if v in valid)


def render_solution_visualization(
    detail: dict,
    insumo_map: dict[int, dict],
    veiculo_map: dict[int, dict],
    *,
    context_key: str,
    pydeck_chart_key: str | None = None,
) -> None:
    """Single PyDeck: solution picker, vehicle multiselect, map, stop table."""
    solucoes = detail.get("solucoes") or []
    if not solucoes:
        st.info("Nenhuma solução otimizada para esta roteirização.")
        return

    deck_key = pydeck_chart_key if pydeck_chart_key is not None else f"pydeck_{context_key}"

    solucoes_sorted = sorted(solucoes, key=lambda s: s["ranking"])

    def _sol_label(s: dict) -> str:
        """Label com emoji indicativo do objetivo_destaque."""
        d = s.get("objetivo_destaque")
        emoji_map = {
            "distancia": "📏",
            "prioridade": "🚨",
            "equilibrada": "⚖️",
        }
        objetivo_label_map = {
            "distancia": "Distância",
            "prioridade": "Prioridade",
            "equilibrada": "Equilibrada",
        }
        emoji = emoji_map.get(d, "📍")
        objetivo_label = objetivo_label_map.get(d, "")
        suffix = f" - {objetivo_label}" if objetivo_label else ""
        return f"{emoji} Solução {s['ranking']}{suffix}"

    labels = [_sol_label(solucoes_sorted[i]) for i in range(len(solucoes_sorted))]
    default_label = labels[0] if labels else None
    selected_label = st.pills(
        "Melhores soluções",
        options=labels,
        default=default_label,
        key=f"roteirizacao_sol_{context_key}",
    )
    sol_idx = labels.index(selected_label) if selected_label in labels else 0
    sol = solucoes_sorted[sol_idx]

    with st.container(border=True):
        mc1, mc2 = st.columns(2)
        mc1.metric("📏 Fitness Distância", f"{sol['fitness_distancia'] / 1000:.2f} km")
        mc2.metric("⚡ Penalidade de Prioridade", f"{sol['fitness_prioridade']:.0f}")

    rotas_by_veiculo: dict[int, list[dict]] = {}
    for r in sol.get("roteiros") or []:
        rotas_by_veiculo.setdefault(r["veiculo_id"], []).append(r)

    if not rotas_by_veiculo:
        st.warning("Nenhum roteiro nesta solução.")
        return

    vids_sorted = sorted(rotas_by_veiculo.keys())
    if not vids_sorted:
        st.warning("Nenhum veículo com roteiro nesta solução.")
        return

    selected_vids = _vehicle_multiselect(context_key, sol_idx, vids_sorted, veiculo_map)
    if not selected_vids:
        st.info(
            "Nenhum veículo selecionado. Escolha um ou mais na lista acima para ver o mapa e a tabela."
        )
        return

    roteiros_sel: list[dict] = []
    cap_parts: list[str] = []
    for vid in selected_vids:
        v_rotas = rotas_by_veiculo[vid]
        if len(v_rotas) != 1:
            st.warning("Esperado um roteiro por veículo nesta solução.")
        roteiro = v_rotas[0]
        roteiros_sel.append(roteiro)
        placa = veiculo_map.get(vid, {}).get("placa", str(vid))
        cap_parts.append(
            f"{placa}: {roteiro['distancia_total_m'] / 1000:.1f} km, "
            f"penal. {roteiro['prioridade_penalty']:.0f}"
        )
    st.markdown(
        f"<p style='font-size: 1.1rem;'><strong>{' · '.join(cap_parts)}</strong></p>",
        unsafe_allow_html=True,
    )

    deck = _build_map_multi_roteiros(detail, roteiros_sel, insumo_map)
    st.pydeck_chart(deck, key=deck_key)

    rows = []
    for vid in selected_vids:
        v_rotas = rotas_by_veiculo[vid]
        roteiro = v_rotas[0]
        placa = veiculo_map.get(vid, {}).get("placa", str(vid))
        for order, iid in enumerate(_insumo_ids_ordered(roteiro), start=1):
            ins = insumo_map.get(iid, {})
            rows.append(
                {
                    "Veículo": placa,
                    "Ordem": order,
                    "Remédio": ins.get("remedio", "?"),
                    "Prioridade": ins.get("prioridade", "?"),
                    "Latitude": ins.get("latitude", "?"),
                    "Longitude": ins.get("longitude", "?"),
                }
            )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
