"""Reusable PyDeck + tables for roteirização detail / optimization result."""

from __future__ import annotations

import pandas as pd
import pydeck as pdk
import streamlit as st

from app.services.solution_metrics import fmt_minutos

_PATH_PALETTE = [
    [30, 100, 220],
    [220, 80, 40],
    [50, 180, 80],
    [180, 60, 200],
    [240, 160, 30],
    [100, 100, 220],
]


def _rgb(rgb: list[int], alpha: float = 1.0) -> str:
    r, g, b = rgb
    return f"rgba({r}, {g}, {b}, {alpha})"


def _text_color(rgb: list[int]) -> str:
    r, g, b = rgb
    luminance = (0.299 * r) + (0.587 * g) + (0.114 * b)
    return "#111111" if luminance > 170 else "#FFFFFF"


def _text_color_rgba(rgb: list[int], alpha: float) -> str:
    base = _text_color(rgb)
    if base == "#111111":
        return f"rgba(17, 17, 17, {alpha})"
    return f"rgba(255, 255, 255, {alpha})"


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
    vid_color_map: dict[int, list[int]],
) -> pdk.Deck:
    """One Deck, multiple PathLayers — one WebGL context, several route colors."""
    prio_colors = {1: [220, 50, 30], 2: [240, 180, 30], 3: [100, 180, 80]}
    o_lat, o_lon = detail["origem_lat"], detail["origem_lon"]
    layers: list[pdk.Layer] = []
    scatter_by_pos: dict[tuple[float, float], dict] = {}
    path_center_lats: list[float] = []
    path_center_lons: list[float] = []

    for roteiro in roteiros:
        coords = _coords_for_roteiro(detail, roteiro, insumo_map)
        path_points = [[c[1], c[0]] for c in coords]
        color = vid_color_map.get(roteiro["veiculo_id"], _PATH_PALETTE[0])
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
    rotas_by_veiculo: dict[int, list[dict]],
    veiculo_map: dict[int, dict],
    vid_color_map: dict[int, list[int]],
) -> list[int]:
    """Seleciona múltiplos veículos em cards clicáveis para mapa/tabela."""
    valid = set(vids_sorted)
    if not vids_sorted:
        return []

    st.caption("Veículos no mapa")
    selected_vids: list[int] = []
    cards_per_row = 5

    for row_start in range(0, len(vids_sorted), cards_per_row):
        row_vids = vids_sorted[row_start : row_start + cards_per_row]
        cols = st.columns(cards_per_row)
        for col_idx, vid in enumerate(row_vids):
            color = vid_color_map.get(vid, _PATH_PALETTE[0])
            roteiro = (rotas_by_veiculo.get(vid) or [{}])[0]
            placa = veiculo_map.get(vid, {}).get("placa", f"ID {vid}")
            has_stops = bool(roteiro.get("paradas"))
            has_route_metrics = has_stops and (
                "distancia_total_m" in roteiro
                and "prioridade_penalty" in roteiro
                and "custo_total_reais" in roteiro
            )
            total_insumos = len(roteiro.get("paradas") or [])
            dist_km = float(roteiro.get("distancia_total_m", 0.0)) / 1000
            penalty = float(roteiro.get("prioridade_penalty", 0.0))
            cb_key = f"roteirizacao_veh_card_{context_key}_sol{sol_idx}_vid{vid}"

            if not has_stops:
                with cols[col_idx]:
                    st.markdown(
                        (
                            "<div style='background: rgba(128,128,128,0.35);"
                            "border: 1px solid rgba(140,140,140,0.9);"
                            "border-radius: 0.6rem; padding: 0.55rem 0.65rem;"
                            "min-height: 132px; height: 138px; min-width: 200px; margin: 0;'>"
                            f"<p style='margin:0; color:#E5E7EB; line-height:1.25;'>"
                            f"#{vid} · {placa}<br/>Veículo não utilizado"
                            "</p>"
                            "</div>"
                        ),
                        unsafe_allow_html=True,
                    )
                continue

            if cb_key not in st.session_state:
                st.session_state[cb_key] = True

            is_selected = bool(st.session_state.get(cb_key, True))
            text_color = _text_color_rgba(color, 1.0 if is_selected else 0.58)
            card_bg = _rgb(color, 0.94 if is_selected else 0.42)

            st.markdown(
                f"""
                <style>
                .st-key-{cb_key} [data-testid="stCheckbox"] {{
                    background-color: {card_bg} !important;
                    border: 1px solid {_rgb(color, 1.0)} !important;
                    border-radius: 0.6rem !important;
                    padding: 0.55rem 0.65rem !important;
                    min-height: 132px !important;
                    height: 138px !important;
                    min-width: 200px !important;
                    margin: 0 !important;
                }}
                .st-key-{cb_key} [data-testid="stCheckbox"] label {{
                    width: 100% !important;
                    height: 100% !important;
                    cursor: pointer !important;
                }}
                .st-key-{cb_key} [data-testid="stCheckbox"] [data-testid="stMarkdownContainer"],
                .st-key-{cb_key} [data-testid="stCheckbox"] [data-testid="stMarkdownContainer"] p,
                .st-key-{cb_key} [data-testid="stCheckbox"] [data-testid="stMarkdownContainer"] span {{
                    color: {text_color} !important;
                    line-height: 1.25 !important;
                }}
                .st-key-{cb_key} [data-testid="stCheckbox"] [data-testid="stMarkdownContainer"] p {{
                    min-height: 72px !important;
                    text-align: left !important;
                    margin: 0 !important;
                    white-space: pre-line !important;
                }}
                </style>
                """,
                unsafe_allow_html=True,
            )

            details = (
                (
                    f"Distância: {dist_km:.1f} km\nPenalidade: {penalty:.0f}\n"
                    f"Insumos: {total_insumos}\n"
                    f"Custo: R$ {float(roteiro.get('custo_total_reais', 0)):.2f}\n"
                    f"Tempo: {fmt_minutos(roteiro.get('tempo_viagem_minutos'))}"
                )
                if has_route_metrics
                else "Veículo não utilizado\nInsumos: 0"
            )
            label = f"#{vid} · {placa}\n{details}"
            with cols[col_idx]:
                checked = st.checkbox(label, key=cb_key)
            if checked:
                selected_vids.append(vid)

    return sorted(v for v in selected_vids if v in valid)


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
            "tsp": "🚗🚕🚙",
        }
        objetivo_label_map = {
            "distancia": "Distância",
            "prioridade": "Prioridade",
            "equilibrada": "Equilibrada",
            "tsp": "TSP Multi",
        }
        emoji = emoji_map.get(d, "📍")
        objetivo_label = objetivo_label_map.get(d, "")
        suffix = f" - {objetivo_label}" if objetivo_label else ""
        algo = s.get("algoritmo")
        algo_tag = f" ({algo})" if algo else ""
        return f"{emoji} Solução {s['ranking']}{suffix}{algo_tag}"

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

    with st.container(border=True):
        m_cost, m_p1_last, m_p1_90, m_p1_75 = st.columns(4)
        ct = sol.get("custo_total_reais")
        m_cost.metric("Custo Total", f"R$ {ct:.2f}" if ct is not None else "—")
        m_p1_last.metric("Última Entrega P1", fmt_minutos(sol.get("p1_ultima_entrega_minutos")))
        m_p1_90.metric("P1 90%", fmt_minutos(sol.get("p1_percentil_90_minutos")))
        m_p1_75.metric("P1 75%", fmt_minutos(sol.get("p1_percentil_75_minutos")))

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

    vid_color_map = {
        vid: _PATH_PALETTE[idx % len(_PATH_PALETTE)] for idx, vid in enumerate(vids_sorted)
    }

    selected_vids = _vehicle_multiselect(
        context_key,
        sol_idx,
        vids_sorted,
        rotas_by_veiculo,
        veiculo_map,
        vid_color_map,
    )
    if not selected_vids:
        st.info(
            "Nenhum veículo selecionado. Escolha um ou mais na lista acima para ver o mapa e a tabela."
        )
        return

    roteiros_sel: list[dict] = []
    for vid in selected_vids:
        v_rotas = rotas_by_veiculo[vid]
        if len(v_rotas) != 1:
            st.warning("Esperado um roteiro por veículo nesta solução.")
        roteiro = v_rotas[0]
        roteiros_sel.append(roteiro)

    deck = _build_map_multi_roteiros(detail, roteiros_sel, insumo_map, vid_color_map)
    st.pydeck_chart(
        deck,
        key=deck_key,
        height=500,
        use_container_width=True,
    )

    rows = []
    for vid in selected_vids:
        v_rotas = rotas_by_veiculo[vid]
        roteiro = v_rotas[0]
        placa = veiculo_map.get(vid, {}).get("placa", str(vid))
        ordered_ids = _insumo_ids_ordered(roteiro)
        if not ordered_ids:
            rows.append(
                {
                    "Veículo": placa,
                    "Ordem": "—",
                    "Remédio": "—",
                    "Prioridade": "—",
                    "Latitude": "—",
                    "Longitude": "—",
                    "Status": "Veículo não utilizado",
                }
            )
            continue

        for order, iid in enumerate(ordered_ids, start=1):
            ins = insumo_map.get(iid, {})
            rows.append(
                {
                    "Veículo": placa,
                    "Ordem": order,
                    "Remédio": ins.get("remedio", "?"),
                    "Prioridade": ins.get("prioridade", "?"),
                    "Latitude": ins.get("latitude", "?"),
                    "Longitude": ins.get("longitude", "?"),
                    "Status": "Utilizado",
                }
            )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def render_chat_map_payload(
    payload: dict | None,
    *,
    key_prefix: str = "chat_map",
) -> None:
    """
    Mapa PyDeck no chat, alinhado a `_build_map_multi_roteiros` / tela de roteirização.
    `payload` vem do campo `map_payload` do POST `/chat`.
    """
    if not payload:
        return
    layers = payload.get("layers") or []
    if not layers:
        return
    insumos_raw = payload.get("insumos") or {}
    insumo_map: dict[int, dict] = {}
    for k, v in insumos_raw.items():
        try:
            ik = int(k)
        except (TypeError, ValueError):
            continue
        insumo_map[ik] = v
    st.subheader("Mapa da rota")
    if len(layers) == 1:
        _render_chat_map_single_layer(layers[0], insumo_map, f"{key_prefix}_0")
    else:
        tab_labels = [str(L.get("label") or f"Entrega {i}") for i, L in enumerate(layers)]
        tabs = st.tabs(tab_labels)
        for i, tab in enumerate(tabs):
            with tab:
                _render_chat_map_single_layer(layers[i], insumo_map, f"{key_prefix}_{i}")


def _render_chat_map_single_layer(
    layer: dict,
    insumo_map: dict[int, dict],
    deck_key: str,
) -> None:
    roteiros = layer.get("roteiros") or []
    if not roteiros:
        st.caption("Sem dados de roteiro para o mapa.")
        return
    detail = {
        "origem_lat": layer["origem_lat"],
        "origem_lon": layer["origem_lon"],
    }
    vids = sorted({r["veiculo_id"] for r in roteiros})
    vid_color_map = {vid: _PATH_PALETTE[idx % len(_PATH_PALETTE)] for idx, vid in enumerate(vids)}
    deck = _build_map_multi_roteiros(detail, roteiros, insumo_map, vid_color_map)
    st.pydeck_chart(
        deck,
        key=deck_key,
        height=500,
        use_container_width=True,
    )
