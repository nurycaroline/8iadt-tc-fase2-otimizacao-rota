import os

import pandas as pd
import requests
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
st.session_state["_active_page"] = "veiculos"


@st.cache_data(show_spinner="Carregando veículos…")
def get_veiculos() -> list[dict]:
    resp = requests.get(f"{BACKEND_URL}/veiculos/", timeout=10)
    resp.raise_for_status()
    return resp.json()


def create_veiculo(data: dict) -> dict:
    resp = requests.post(f"{BACKEND_URL}/veiculos/", json=data, timeout=10)
    resp.raise_for_status()
    return resp.json()


def update_veiculo(veiculo_id: int, data: dict) -> dict:
    resp = requests.put(f"{BACKEND_URL}/veiculos/{veiculo_id}", json=data, timeout=10)
    resp.raise_for_status()
    return resp.json()


def delete_veiculo(veiculo_id: int) -> None:
    resp = requests.delete(f"{BACKEND_URL}/veiculos/{veiculo_id}", timeout=10)
    resp.raise_for_status()


st.header("Cadastro de Veículos")

with st.form("form_veiculo", clear_on_submit=True):
    st.subheader("Novo Veículo")
    col1, col2 = st.columns(2)

    with col1:
        placa = st.text_input("Placa")
        capacidade_kg = st.number_input("Capacidade (kg)", min_value=0.0, value=1000.0, step=10.0)
        volume_m3 = st.number_input("Volume (m³)", min_value=0.0, value=12.0, step=0.5)

    with col2:
        velocidade_media_kmh = st.number_input(
            "Velocidade média (km/h)", min_value=0.0, value=40.0, step=1.0
        )
        custo_por_km = st.number_input("Custo por km (R$)", min_value=0.0, value=2.5, step=0.1)

    submitted = st.form_submit_button("Cadastrar")

    if submitted:
        if not placa:
            st.error("O campo Placa é obrigatório.")
        else:
            try:
                create_veiculo(
                    {
                        "placa": placa.upper().strip(),
                        "capacidade_kg": capacidade_kg,
                        "volume_m3": volume_m3,
                        "velocidade_media_kmh": velocidade_media_kmh,
                        "custo_por_km": custo_por_km,
                    }
                )
                get_veiculos.clear()
                st.success("Veículo cadastrado com sucesso!")
                st.rerun()
            except requests.RequestException as e:
                st.error(f"Erro ao cadastrar veículo: {e}")

st.subheader("Veículos cadastrados")

try:
    veiculos = get_veiculos()
except requests.RequestException as e:
    st.error(f"Erro ao carregar veículos: {e}")
    st.stop()

if not veiculos:
    st.info("Nenhum veículo cadastrado.")
else:
    df = pd.DataFrame(veiculos)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.subheader("Editar Veículo")
    edit_options = {f"{v['id']} — {v['placa']}": v for v in veiculos}
    selected_edit_key = st.selectbox(
        "Selecione o veículo para editar", options=list(edit_options.keys())
    )
    selected_veiculo = edit_options[selected_edit_key]

    with st.form("form_editar_veiculo"):
        edit_col1, edit_col2 = st.columns(2)

        with edit_col1:
            placa_edit = st.text_input("Placa", value=selected_veiculo["placa"])
            capacidade_kg_edit = st.number_input(
                "Capacidade (kg)",
                min_value=0.0,
                value=float(selected_veiculo["capacidade_kg"]),
                step=10.0,
            )
            volume_m3_edit = st.number_input(
                "Volume (m³)",
                min_value=0.0,
                value=float(selected_veiculo["volume_m3"]),
                step=0.5,
            )

        with edit_col2:
            velocidade_media_kmh_edit = st.number_input(
                "Velocidade média (km/h)",
                min_value=0.0,
                value=float(selected_veiculo["velocidade_media_kmh"]),
                step=1.0,
            )
            custo_por_km_edit = st.number_input(
                "Custo por km (R$)",
                min_value=0.0,
                value=float(selected_veiculo["custo_por_km"]),
                step=0.1,
            )

        submit_edit = st.form_submit_button("Salvar alterações")

        if submit_edit:
            if not placa_edit.strip():
                st.error("O campo Placa é obrigatório.")
            else:
                try:
                    update_veiculo(
                        selected_veiculo["id"],
                        {
                            "placa": placa_edit.upper().strip(),
                            "capacidade_kg": capacidade_kg_edit,
                            "volume_m3": volume_m3_edit,
                            "velocidade_media_kmh": velocidade_media_kmh_edit,
                            "custo_por_km": custo_por_km_edit,
                        },
                    )
                    get_veiculos.clear()
                    st.success("Veículo atualizado com sucesso!")
                    st.rerun()
                except requests.RequestException as e:
                    st.error(f"Erro ao atualizar veículo: {e}")

    st.subheader("Remover Veículo")
    options = {f"{v['id']} — {v['placa']}": v["id"] for v in veiculos}
    selected = st.selectbox("Selecione o veículo para remover", options=list(options.keys()))

    if st.button("Remover", type="secondary"):
        st.session_state["confirm_del_veiculo"] = True

    if st.session_state.get("confirm_del_veiculo"):
        st.warning(f"Tem certeza que deseja remover **{selected}**?")
        cc1, cc2 = st.columns(2)
        if cc1.button("Sim, remover", type="primary", key="confirm_del_veiculo_yes"):
            try:
                delete_veiculo(options[selected])
                get_veiculos.clear()
                st.session_state.pop("confirm_del_veiculo", None)
                st.success("Veículo removido com sucesso!")
                st.rerun()
            except requests.RequestException as e:
                st.error(f"Erro ao remover veículo: {e}")
        if cc2.button("Cancelar", key="confirm_del_veiculo_no"):
            st.session_state.pop("confirm_del_veiculo", None)
            st.rerun()
