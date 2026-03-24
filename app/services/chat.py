"""Serviço de chat — toda a lógica de negócio extraída de app/api/routes/chat.py."""

import html
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi.encoders import jsonable_encoder
from sqlalchemy import and_, select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore
from sqlalchemy.orm import selectinload  # type: ignore

from app.api.schemas.chat import ChatResponse
from app.db.enums import SolucaoAlgoritmo
from app.db.models import Insumo, Roteiro, Roteirizacao, Solucao, Veiculo
from app.llm import LLMService

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

# Datas/horas locais: sempre este fuso; não incluir o nome IANA em mensagens ao usuário.
_TZ_BR = ZoneInfo("America/Sao_Paulo")

_PRIORIDADE_LABEL = {1: "Alta", 2: "Média", 3: "Baixa"}


def _nfc_lower(s: str) -> str:
    """NFC + lower — evita falha de substrings em PT-BR (ex.: relatório NFD vs NFC)."""
    return unicodedata.normalize("NFC", (s or "").strip()).lower()

_RELATORIO_TIPO_RESPOSTAS = frozenset({
    "relatorio_diario",
    "relatorio_semanal",
    "relatorio_generico_diario_e_semanal",
    "relatorio_otimizacao_diaria",
    "relatorio_otimizacao_semanal",
    "relatorio_breakdown",
})

# ---------------------------------------------------------------------------
# Period dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Period:
    label: str
    start_utc_naive: datetime
    end_utc_naive: datetime


# ---------------------------------------------------------------------------
# LLM singleton
# ---------------------------------------------------------------------------

_llm_service = LLMService()


# ---------------------------------------------------------------------------
# Conversões & utilitários
# ---------------------------------------------------------------------------


def _distancia_km_from_m(m: float) -> float:
    return round(float(m) / 1000.0, 6)


def _safe_coord_float(val: Any) -> float | None:
    """Converte coordenada para float JSON-safe (evita numpy / None)."""
    if val is None:
        return None
    try:
        x = float(val)
    except (TypeError, ValueError):
        return None
    if x != x:  # NaN
        return None
    return x


def _normalize_placa(placa: str) -> str:
    """
    Normaliza entrada do usuário para comparar com `Veiculo.placa` no banco.
    Ex.: " abc - 1234 " -> "ABC-1234"
    Ex.: "ABC1234" -> "ABC-1234"
    """
    s = (placa or "").strip().upper()
    if not s:
        return s

    s = re.sub(r"\s+", "", s)

    m = re.match(r"^([A-Z]{3})-?(\d{4})$", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}"

    s2 = re.sub(r"[^A-Z0-9]", "", s)
    m2 = re.match(r"^([A-Z]{3})(\d{4})$", s2)
    if m2:
        return f"{m2.group(1)}-{m2.group(2)}"

    return s


def _created_to_local_date_str(created_at: datetime | str | None) -> str:
    if created_at is None:
        return "—"
    if isinstance(created_at, str):
        s = created_at.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
    else:
        dt = created_at
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(_TZ_BR)
    return local.strftime("%d/%m/%Y")


# ---------------------------------------------------------------------------
# Inferência de período a partir de texto
# ---------------------------------------------------------------------------


def _infer_periodo_key_from_text(lowered: str) -> str:
    """Mapeia expressões em PT-BR para o enum `periodo` da tool (horário de Brasília)."""
    if "amanhã" in lowered or "manha" in lowered:
        return "amanha"
    if "ontem" in lowered:
        return "ontem"
    if (
        "semana que vem" in lowered
        or "semana seguinte" in lowered
        or "próxima semana" in lowered
        or "proxima semana" in lowered
    ):
        return "semana_que_vem"
    if "semana passada" in lowered:
        return "semana_passada"
    if (
        "dessa semana" in lowered
        or "semana corrente" in lowered
        or "semana atual" in lowered
        or "essa semana" in lowered
    ):
        return "semana_corrente"
    if "mês que vem" in lowered or "mes que vem" in lowered or "próximo mês" in lowered or "proximo mes" in lowered:
        return "mes_que_vem"
    if "ano que vem" in lowered or "próximo ano" in lowered or "proximo ano" in lowered:
        return "ano_que_vem"
    if "últimos 7" in lowered or "ultimos 7" in lowered or "a partir de hoje" in lowered:
        return "ultimos_7_dias"
    if "hoje" in lowered:
        return "hoje"
    return "hoje"


def _infer_periodo_para_relatorio(lowered: str) -> str:
    """Período padrão para relatórios/listagens (dados já no banco)."""
    if "hoje" in lowered:
        return "hoje"
    if "amanhã" in lowered or "manha" in lowered:
        return "amanha"
    if "ontem" in lowered:
        return "ontem"
    if "semana" in lowered:
        return "semana_corrente"
    if any(
        x in lowered
        for x in (
            "todas as entregas",
            "todas entregas",
            "entregas registradas",
            "entregas cadastradas",
            "lista de entregas",
            "entregas programadas",
            "completo",
        )
    ) or ("todas" in lowered and "entregas" in lowered):
        return "ultimos_12_meses"
    return "semana_corrente"


def _infer_periodo_from_history(history: list[dict[str, str]]) -> str:
    """Busca nas mensagens anteriores do usuário qual período foi mencionado."""
    for m in reversed(history):
        if m.get("role") == "user":
            content_lower = m.get("content", "").lower()
            has_route_context = any(
                kw in content_lower
                for kw in ("rota", "entrega", "programação", "programacao", "roteiro")
            )
            if has_route_context:
                return _infer_periodo_key_from_text(content_lower)
    return "hoje"


# ---------------------------------------------------------------------------
# Heurísticas NLP
# ---------------------------------------------------------------------------


def _infer_campos_lista_medicamentos(lowered: str) -> list[str]:
    """Detecta se o usuário pediu colunas além do nome (cadastro de insumos)."""
    out: list[str] = []
    if re.search(r"\bprioridades?\b", lowered):
        out.append("prioridade")
    if re.search(r"\bpeso\b", lowered) or "gramas" in lowered:
        out.append("peso")
    if re.search(r"\bvolume\b", lowered) or "m³" in lowered or "m3" in lowered or "m^3" in lowered:
        out.append("volume")
    # ordem estável: prioridade, peso, volume
    order = ("prioridade", "peso", "volume")
    seen: set[str] = set()
    ordered: list[str] = []
    for k in order:
        if k in out and k not in seen:
            seen.add(k)
            ordered.append(k)
    return ordered


def _normalize_lista_medicamentos_campos(raw: Any) -> list[str] | None:
    """Normaliza argumentos da tool ou None."""
    if raw is None:
        return None
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return None
    allowed = {"peso", "volume", "prioridade"}
    out: list[str] = []
    for x in raw:
        if not isinstance(x, str):
            continue
        k = x.strip().lower()
        if k in allowed and k not in out:
            out.append(k)
    order = ("prioridade", "peso", "volume")
    return [k for k in order if k in out] if out else None


def _heuristic_lista_medicamentos_args(user_input: str) -> dict | None:
    """
    Lista nomes de medicamentos do cadastro (insumos), sem mapa nem dados de rota.
    Por padrão só nomes; se o texto pedir peso, volume ou prioridade, inclui essas colunas.
    Não rouba pedidos de relatório formal (palavra 'relatório').
    """
    lowered = _nfc_lower(user_input)
    if "relatório" in lowered or "relatorio" in lowered:
        return None
    if re.search(r"\brotas?\b", lowered):
        return None
    if any(
        w in lowered
        for w in (
            "roteiro",
            "roteirização",
            "roteirizacao",
            "entrega #",
        )
    ):
        return None
    phrases = (
        "lista de medicamentos",
        "listar medicamentos",
        "listagem de medicamentos",
        "listagem dos medicamentos",
        "quais medicamentos",
        "quais os medicamentos",
        "medicamentos cadastrados",
        "nome dos medicamentos",
        "nomes dos medicamentos",
        "medicamentos existentes",
        "todos os medicamentos",
        "catalogo de medicamentos",
        "catálogo de medicamentos",
    )
    campos = _infer_campos_lista_medicamentos(lowered)
    has_med = "medicamento" in lowered
    matches_phrase = any(p in lowered for p in phrases)
    matches_alt = bool(campos) and has_med and any(
        k in lowered
        for k in (
            "lista",
            "listagem",
            "listar",
            "quais",
            "mostre",
            "traga",
            "cadastro",
            "cadastrados",
            "catálogo",
            "catalogo",
            "nome",
            "nomes",
        )
    )
    if not matches_phrase and not matches_alt:
        return None
    args: dict[str, Any] = {"intent": "lista_medicamentos"}
    if campos:
        args["lista_medicamentos_campos"] = campos
    return args


def _heuristic_relatorio_args(user_input: str) -> dict | None:
    """
    Pedidos explícitos de relatório/listagem → consulta ao banco (não confundir com gerar rotas na UI).
    """
    lowered = _nfc_lower(user_input)
    if "relatório" not in lowered and "relatorio" not in lowered:
        return None
    periodo = _infer_periodo_para_relatorio(lowered)
    listagem = any(
        p in lowered
        for p in (
            "todas as entregas",
            "todas entregas",
            "entregas registradas",
            "entregas cadastradas",
            "lista de entregas",
            "entregas programadas",
        )
    ) or ("todas" in lowered and "entregas" in lowered)
    if listagem:
        return {"intent": "programacao_entregas", "periodo": periodo}
    if periodo in ("hoje", "amanha", "ontem"):
        return {"intent": "relatorio", "periodo": periodo, "relatorio_tipo": "diario"}
    return {
        "intent": "relatorio",
        "periodo": periodo,
        "relatorio_tipo": "diario_semanal_combinado",
    }


def _heuristic_instrucoes_motorista_args(user_input: str) -> dict | None:
    """Detecta pedidos de manual/ordens de parada do motorista."""
    lowered = _nfc_lower(user_input)

    if "minhas paradas" in lowered:
        args: dict[str, Any] = {
            "intent": "instrucoes_motorista",
            "_sub": "minhas_paradas",
            "periodo": _infer_periodo_key_from_text(lowered),
        }
        m_id = re.search(r"#\s*(\d+)", lowered)
        if m_id:
            args["roteirizacao_id"] = int(m_id.group(1))
        return args

    is_paradas_periodo = any(
        phrase in lowered
        for phrase in (
            "ordens de parada",
            "ordem de parada",
            "listar paradas",
            "lista de paradas",
            "sequência de paradas",
            "sequencia de paradas",
        )
    )
    if is_paradas_periodo:
        args = {
            "intent": "instrucoes_motorista",
            "_sub": "paradas_periodo",
            "periodo": _infer_periodo_key_from_text(lowered),
        }
        m_id = re.search(r"#\s*(\d+)", lowered)
        if m_id:
            args["roteirizacao_id"] = int(m_id.group(1))
        return args

    is_manual = any(
        phrase in lowered
        for phrase in (
            "manual do motorista",
            "manual para o motorista",
            "manual para motorista",
            "instruções da entrega",
            "instrucoes da entrega",
            "instruções para o motorista",
            "instrucoes para o motorista",
            "instruções para motorista",
            "instrucoes para motorista",
            "instruções do motorista",
            "instrucoes do motorista",
        )
    )
    if not is_manual:
        return None

    args = {"intent": "instrucoes_motorista", "_sub": "manual_completo"}
    m_id = re.search(r"#\s*(\d+)", lowered)
    if m_id:
        args["roteirizacao_id"] = int(m_id.group(1))
    return args


def _heuristic_logistica_args(user_input: str) -> dict | None:
    """
    Evita que o modelo responda em texto sem chamar a tool em perguntas claras de rota.
    """
    lowered = _nfc_lower(user_input)
    if "relatório" in lowered or "relatorio" in lowered:
        return None

    minha_rota = any(
        phrase in lowered
        for phrase in (
            "minha rota",
            "minhas rotas",
            "minha roteirização",
            "minha roteirizacao",
            "meu roteiro",
            "qual a minha rota",
            "qual é minha rota",
            "qual e minha rota",
            "qual minha rota",
            "a minha rota",
        )
    )
    if not minha_rota:
        return None

    return {
        "intent": "rotas_minhas",
        "periodo": _infer_periodo_key_from_text(lowered),
    }


# ---------------------------------------------------------------------------
# Parsing de datas
# ---------------------------------------------------------------------------


def _parse_data_referencia_str(raw: str) -> date | None:
    """Aceita ISO YYYY-MM-DD, DD/MM/AAAA ou DD/MM (ano = ano corrente no horário de Brasília)."""
    s = (raw or "").strip()
    if not s:
        return None
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        try:
            y, mo, d = (int(x) for x in s.split("-"))
            return date(y, mo, d)
        except ValueError:
            return None
    m = re.match(r"^(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?$", s)
    if not m:
        return None
    d, mo = int(m.group(1)), int(m.group(2))
    y_raw = m.group(3)
    if y_raw:
        y = int(y_raw)
        if y < 100:
            y += 2000
    else:
        y = datetime.now(_TZ_BR).date().year
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def _parse_loose_date_from_user_text(text: str) -> date | None:
    """Extrai uma data do texto (evita confundir com IDs soltos)."""
    stripped = text.strip()
    if not stripped:
        return None
    if len(stripped) <= 12 and "/" in stripped:
        return _parse_data_referencia_str(stripped)
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", stripped)
    if m:
        return _parse_data_referencia_str(m.group(1))
    m2 = re.search(r"\b(\d{1,2}/\d{1,2}(?:/\d{2,4})?)\b", stripped)
    if m2:
        return _parse_data_referencia_str(m2.group(1))
    return None


# ---------------------------------------------------------------------------
# Follow-up no histórico
# ---------------------------------------------------------------------------


def _extract_vehicle_hint_from_history(history: list[dict[str, str]]) -> dict[str, Any]:
    """Última menção a veículo/placa nas mensagens do usuário (para follow-up de data)."""
    for m in reversed(history):
        if m.get("role") != "user":
            continue
        content = m.get("content") or ""
        vid, placa = _parse_vehicle_filter_from_text(content, content.lower())
        if vid:
            return {"veiculo_id": vid[0]}
        if placa:
            return {"placa": placa}
    return {}


def _detect_followup_date_input(
    user_input: str,
    history: list[dict[str, str]] | None,
) -> dict | None:
    """Usuário responde só com uma data após o assistente pedir a data."""
    if not history:
        return None
    last_assistant = ""
    for m in reversed(history):
        if m.get("role") == "assistant":
            last_assistant = m.get("content", "")
            break
    if not last_assistant:
        return None
    la_lower = last_assistant.lower()
    was_asking_for_date = any(
        kw in la_lower
        for kw in (
            "qual a data",
            "qual data",
            "informe a data",
            "informe data",
            "data da rota",
            "data desejada",
            "para qual data",
            "em qual data",
            "período desejado",
            "periodo desejado",
            "dia específico",
            "qual dia",
        )
    )
    if not was_asking_for_date:
        return None
    stripped = user_input.strip()
    d = _parse_data_referencia_str(stripped)
    if d is None:
        return None
    out: dict[str, Any] = {
        "intent": "rotas_minhas",
        "data_referencia": d.isoformat(),
    }
    out.update(_extract_vehicle_hint_from_history(history))
    return out


def _detect_followup_vehicle_input(
    user_input: str,
    history: list[dict[str, str]] | None,
) -> dict | None:
    """
    Detecta quando o usuário envia apenas uma placa ou ID de veículo
    como resposta ao sistema ter pedido essa informação.
    """
    if not history:
        return None

    last_assistant = ""
    for m in reversed(history):
        if m.get("role") == "assistant":
            last_assistant = m.get("content", "")
            break
    if not last_assistant:
        return None

    la_lower = last_assistant.lower()
    was_asking_for_vehicle = any(
        kw in la_lower
        for kw in (
            "veículos disponíveis",
            "informe o",
            "confirme a placa",
            "qual veículo",
            "qual a placa",
        )
    )
    if not was_asking_for_vehicle:
        return None

    stripped = user_input.strip()
    lowered = stripped.lower()

    placa_match = re.match(r"^([A-Za-z]{3})\s*-?\s*(\d{4})$", stripped)
    if placa_match:
        periodo = _infer_periodo_from_history(history)
        return {"intent": "rotas_minhas", "periodo": periodo, "placa": stripped}

    id_match = re.match(r"^(\d+)$", stripped)
    if id_match:
        periodo = _infer_periodo_from_history(history)
        return {"intent": "rotas_minhas", "periodo": periodo, "veiculo_id": int(id_match.group(1))}

    v_match = re.match(r"^ve[íi]culo\s*#?\s*(\d+)$", lowered)
    if v_match:
        periodo = _infer_periodo_from_history(history)
        return {"intent": "rotas_minhas", "periodo": periodo, "veiculo_id": int(v_match.group(1))}

    return None


# ---------------------------------------------------------------------------
# Parsing de veículo no texto
# ---------------------------------------------------------------------------


def _parse_vehicle_filter_from_text(user_input: str, lowered: str) -> tuple[list[int], str | None]:
    veiculo_ids: list[int] = []
    placa: str | None = None

    m = re.search(r"(ve[íi]culo|veiculo)\s*#?\s*(\d+)", lowered)
    if m:
        veiculo_ids.append(int(m.group(2)))

    if not veiculo_ids:
        m_id = re.search(r"\b(id)\s*#?\s*(\d+)\b", lowered)
        if m_id:
            veiculo_ids.append(int(m_id.group(2)))

    m_placa = re.search(r"\b([A-Za-z]{3})\s*-?\s*(\d{4})\b", user_input)
    if m_placa:
        placa_raw = f"{m_placa.group(1)}{m_placa.group(2)}"
        placa = _normalize_placa(placa_raw)

    return veiculo_ids, placa


# ---------------------------------------------------------------------------
# Period helpers
# ---------------------------------------------------------------------------


def _sao_paulo_now() -> datetime:
    return datetime.now(_TZ_BR)


def _start_end_for_week_seg_dom(local_day: date) -> tuple[date, date]:
    monday = local_day - timedelta(days=local_day.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def _period_from_local_dates(start_local: date, end_local: date, label: str) -> Period:
    start_local_dt = datetime.combine(start_local, time.min, tzinfo=_TZ_BR)
    end_local_dt = datetime.combine(end_local, time.max, tzinfo=_TZ_BR)
    start_utc = start_local_dt.astimezone(timezone.utc).replace(tzinfo=None)
    end_utc = end_local_dt.astimezone(timezone.utc).replace(tzinfo=None)
    return Period(label=label, start_utc_naive=start_utc, end_utc_naive=end_utc)


def _period_local_date_bounds(period: Period) -> tuple[date, date]:
    s = period.start_utc_naive.replace(tzinfo=timezone.utc).astimezone(_TZ_BR).date()
    e = period.end_utc_naive.replace(tzinfo=timezone.utc).astimezone(_TZ_BR).date()
    return s, e


def _period_next_calendar_month() -> Period:
    now_local = _sao_paulo_now().date()
    y, m = now_local.year, now_local.month
    if m == 12:
        first = date(y + 1, 1, 1)
    else:
        first = date(y, m + 1, 1)
    if first.month == 12:
        last = date(first.year + 1, 1, 1) - timedelta(days=1)
    else:
        last = date(first.year, first.month + 1, 1) - timedelta(days=1)
    return _period_from_local_dates(first, last, f"Mês que vem: {first:%d/%m/%Y} a {last:%d/%m/%Y}")


def _period_next_calendar_year() -> Period:
    y = _sao_paulo_now().date().year + 1
    first = date(y, 1, 1)
    last = date(y, 12, 31)
    return _period_from_local_dates(first, last, f"Ano que vem: {y}")


def _period_from_tool_periodo(periodo: str | None) -> Period:
    """Converte o enum enviado pela tool em `Period` (horário de Brasília)."""
    key = (periodo or "hoje").strip().lower()
    now_local = _sao_paulo_now().date()
    week_monday, week_sunday = _start_end_for_week_seg_dom(now_local)
    next_week_monday = week_monday + timedelta(days=7)
    next_week_sunday = next_week_monday + timedelta(days=6)
    prev_week_monday = week_monday - timedelta(days=7)
    prev_week_sunday = prev_week_monday + timedelta(days=6)

    if key in ("hoje",):
        return _period_from_local_dates(now_local, now_local, f"Hoje: {now_local:%d/%m}")
    if key in ("amanha", "amanhã"):
        d = now_local + timedelta(days=1)
        return _period_from_local_dates(d, d, f"Amanhã: {d:%d/%m}")
    if key == "ontem":
        d = now_local - timedelta(days=1)
        return _period_from_local_dates(d, d, f"Ontem: {d:%d/%m}")
    if key == "semana_que_vem":
        return _period_from_local_dates(
            next_week_monday,
            next_week_sunday,
            f"Semana que vem (Seg–Dom): {next_week_monday:%d/%m} a {next_week_sunday:%d/%m}",
        )
    if key == "semana_passada":
        return _period_from_local_dates(
            prev_week_monday,
            prev_week_sunday,
            f"Semana passada (Seg–Dom): {prev_week_monday:%d/%m} a {prev_week_sunday:%d/%m}",
        )
    if key == "semana_corrente":
        return _period_from_local_dates(
            week_monday,
            week_sunday,
            f"Semana corrente (Seg–Dom): {week_monday:%d/%m} a {week_sunday:%d/%m}",
        )
    if key == "ultimos_7_dias":
        start_local = now_local - timedelta(days=6)
        end_local = now_local
        return _period_from_local_dates(start_local, end_local, f"Últimos 7 dias: {start_local:%d/%m} a {end_local:%d/%m}")
    if key == "mes_que_vem":
        return _period_next_calendar_month()
    if key == "ano_que_vem":
        return _period_next_calendar_year()
    if key == "ano_corrente":
        y = now_local.year
        return _period_from_local_dates(
            date(y, 1, 1), date(y, 12, 31), f"Ano corrente ({y})"
        )
    if key == "ultimos_12_meses":
        end_local = now_local
        start_local = end_local - timedelta(days=365)
        return _period_from_local_dates(
            start_local,
            end_local,
            f"Últimos 12 meses: {start_local:%d/%m/%Y} a {end_local:%d/%m/%Y}",
        )
    return _period_from_local_dates(now_local, now_local, f"Hoje: {now_local:%d/%m}")


def _resolve_period_for_tool(args: dict[str, Any], user_input: str, periodo_key: str) -> Period:
    """Prioriza `data_referencia` da tool; senão data só no texto; senão data embutida; senão enum `periodo`."""
    ref = args.get("data_referencia")
    if isinstance(ref, str) and ref.strip():
        d = _parse_data_referencia_str(ref.strip())
        if d:
            return _period_from_local_dates(d, d, f"Data indicada: {d:%d/%m/%Y}")
    stripped = (user_input or "").strip()
    if stripped:
        d_only = _parse_data_referencia_str(stripped)
        if d_only:
            return _period_from_local_dates(d_only, d_only, f"Data inferida do texto: {d_only:%d/%m/%Y}")
    loose = _parse_loose_date_from_user_text(user_input)
    if loose:
        return _period_from_local_dates(loose, loose, f"Data inferida do texto: {loose:%d/%m/%Y}")
    return _period_from_tool_periodo(periodo_key)


def _parse_period(lowered: str) -> Period:
    now_local = _sao_paulo_now().date()
    week_monday, week_sunday = _start_end_for_week_seg_dom(now_local)

    if "semana passada" in lowered:
        start_local = week_monday - timedelta(days=7)
        end_local = week_sunday - timedelta(days=7)
        label = f"Semana passada (Seg–Dom): {start_local:%d/%m} a {end_local:%d/%m}"
    elif "dessa semana" in lowered or "semana corrente" in lowered or "semana atual" in lowered or "essa semana" in lowered:
        start_local = week_monday
        end_local = week_sunday
        label = f"Dessa semana (Seg–Dom): {start_local:%d/%m} a {end_local:%d/%m}"
    elif "a partir de hoje" in lowered and ("relatorio" in lowered or "relatório" in lowered or "semanal" in lowered):
        start_local = now_local - timedelta(days=6)
        end_local = now_local
        label = f"Últimos 7 dias (a partir de hoje): {start_local:%d/%m} a {end_local:%d/%m}"
    else:
        start_local = week_monday
        end_local = week_sunday
        label = f"Semana corrente (Seg–Dom): {start_local:%d/%m} a {end_local:%d/%m}"

    return _period_from_local_dates(start_local, end_local, label)


def _parse_routes_period(lowered: str) -> Period:
    now_local_date = _sao_paulo_now().date()
    week_monday, week_sunday = _start_end_for_week_seg_dom(now_local_date)
    next_week_monday = week_monday + timedelta(days=7)
    next_week_sunday = next_week_monday + timedelta(days=6)
    prev_week_monday = week_monday - timedelta(days=7)
    prev_week_sunday = prev_week_monday + timedelta(days=6)

    if "amanhã" in lowered or "manha" in lowered:
        d = now_local_date + timedelta(days=1)
        return _period_from_local_dates(d, d, f"Amanhã: {d:%d/%m}")

    if "ontem" in lowered:
        d = now_local_date - timedelta(days=1)
        return _period_from_local_dates(d, d, f"Ontem: {d:%d/%m}")

    if "semana que vem" in lowered or "semana seguinte" in lowered or "semana da próxima" in lowered or "próxima semana" in lowered or "proxima semana" in lowered:
        return _period_from_local_dates(next_week_monday, next_week_sunday, f"Semana que vem (Seg–Dom): {next_week_monday:%d/%m} a {next_week_sunday:%d/%m}")

    if "semana passada" in lowered:
        return _period_from_local_dates(prev_week_monday, prev_week_sunday, f"Semana passada (Seg–Dom): {prev_week_monday:%d/%m} a {prev_week_sunday:%d/%m}")

    return _period_from_local_dates(now_local_date, now_local_date, f"Hoje: {now_local_date:%d/%m}")


def _is_routes_query_request(lowered: str) -> bool:
    return ("rotas" in lowered or "rota" in lowered) and (
        "hoje" in lowered or "amanhã" in lowered or "manha" in lowered or "ontem" in lowered or "semana" in lowered
    )


def _is_my_routes_request(lowered: str) -> bool:
    return "minhas" in lowered or "meu" in lowered or "minha" in lowered


def _parse_entrega_id(lowered: str) -> int | None:
    """Interpreta ID de roteirização a partir de texto do usuário (ex.: entrega #1)."""
    m = re.search(r"entrega\s*#?\s*(\d+)", lowered)
    if not m:
        return None
    return int(m.group(1))


# ---------------------------------------------------------------------------
# Exibição simplificada (Markdown)
# ---------------------------------------------------------------------------


def _paradas_list_ordenadas(paradas: list[dict] | None) -> list[dict]:
    pl = list(paradas or [])

    def _k(p: dict) -> int:
        o = p.get("ordem") if p.get("ordem") is not None else p.get("sequencia")
        try:
            return int(o)
        except (TypeError, ValueError):
            return 0

    pl.sort(key=_k)
    return pl


def _paradas_ordenadas(rt: dict) -> list[dict]:
    return _paradas_list_ordenadas(rt.get("paradas"))


def _fmt_coord_parada(val: Any) -> str:
    if val is None:
        return "—"
    try:
        return f"{float(val):.5f}"
    except (TypeError, ValueError):
        return "—"


def _insumo_endereco_ou_coords(ins: Insumo | None) -> str | None:
    """Texto para o usuário: endereço cadastrado ou coordenadas."""
    if ins is None:
        return None
    e = (ins.endereco or "").strip()
    if e:
        return e
    return f"{ins.latitude:.5f}, {ins.longitude:.5f}"


def _display_local_parada(p: dict) -> str:
    """Endereço da parada se existir no payload; senão [lat, lon] formatado."""
    end = (p.get("endereco") or "").strip()
    if end:
        return end
    lat = _fmt_coord_parada(p.get("latitude"))
    lon = _fmt_coord_parada(p.get("longitude"))
    if lat == "—" or lon == "—":
        return "—"
    return f"[{lat}, {lon}]"


def _md_table_cell_local(s: str) -> str:
    return (s or "—").replace("|", "·").replace("\n", " ")


def _html_card_parada_itinerario(p: dict, ordem: int) -> str:
    """
    Cartão em flex (pai): número em destaque, cidade, medicamento, endereço (ou coordenadas).
    """
    cid = (p.get("cidade") or "").strip() or "—"
    dest = (p.get("remedio") or "").strip() or "—"
    local = _display_local_parada(p)
    return (
        '<div class="roteiro-parada-card" style="'
        "border:1px solid rgba(128,128,128,0.45);border-radius:8px;padding:0.5rem 0.65rem;"
        "min-width:8.5rem;max-width:14rem;display:flex;flex-direction:column;gap:0.2rem;"
        "line-height:1.35;font-size:0.9rem;"
        '">'
        f'<div style="font-weight:700;color:#ff9800;font-size:1.05em;line-height:1.15;">{ordem}</div>'
        f"<div>{html.escape(dest)}</div>"
        f'<div style="white-space:normal;word-break:break-word;font-variant-numeric:tabular-nums;">'
        f"{html.escape(local)}</div>"
        "</div>"
    )


def _markdown_tabela_paradas_itinerario(paradas: list[dict]) -> str:
    """HTML em cartões — melhor para manual do motorista e rotas por período no chat."""
    if not paradas:
        return "*Sem paradas neste roteiro.*\n"
    ordenadas = _paradas_list_ordenadas(paradas)
    cards = "".join(
        _html_card_parada_itinerario(p, idx) for idx, p in enumerate(ordenadas, start=1)
    )
    return (
        '<div class="roteiro-paradas-grid" style="display:flex;flex-wrap:wrap;gap:0.5rem;align-items:stretch;margin-bottom:0.75rem;">'
        + cards
        + "</div>"
    )


def _markdown_paradas_tabela_detalhada(paradas: list[dict]) -> str:
    """Tabela Markdown — itinerário em relatórios; local = endereço ou coordenadas."""
    ordenadas = _paradas_list_ordenadas(paradas)
    if not ordenadas:
        return "*Sem paradas neste roteiro.*\n"
    linhas: list[str] = []
    for p in ordenadas:
        ordem = p.get("ordem", "—")
        cidade = (p.get("cidade") or "").strip() or "—"
        remedio = p.get("remedio") or "—"
        prio_num = p.get("prioridade")
        prio = _PRIORIDADE_LABEL.get(prio_num, str(prio_num) if prio_num else "—")
        local = _md_table_cell_local(_display_local_parada(p))
        linhas.append(f"| {ordem} | {cidade} | {remedio} | {prio} | {local} |")
    return (
        "| Ordem | Cidade | Medicamento | Prioridade | Endereço |\n"
        "|-------|--------|-------------|------------|----------|\n"
        + "\n".join(linhas)
        + "\n"
    )


def _markdown_itinerarios_por_veiculo(rotas_enriquecidas: list[dict], vid: int) -> str:
    """Trecho de itinerário só para um veículo (sem título ###/#### de veículo)."""
    blocos: list[str] = []
    for item in rotas_enriquecidas:
        riz_id = item["entrega"]["id"]
        data_fmt = ((item["entrega"].get("data_programada_fmt") or "—") or "").strip() or "—"
        for rt in item.get("rotas_top") or []:
            if rt["veiculo_id"] != vid:
                continue
            blocos.append(f"**Entrega #{riz_id}** · {data_fmt}\n")
            blocos.append(_markdown_tabela_paradas_itinerario(_paradas_ordenadas(rt)))
    return "\n".join(blocos).rstrip()


def _markdown_itinerarios_rotas_enriquecidas(rotas_enriquecidas: list[dict]) -> str:
    """Todos os veículos com subtítulo por veículo (relatório: tabela Markdown por roteiro)."""
    if not rotas_enriquecidas:
        return ""
    by_vid: dict[int, list[tuple[int, str, dict]]] = defaultdict(list)
    for item in rotas_enriquecidas:
        riz_id = item["entrega"]["id"]
        data_fmt = ((item["entrega"].get("data_programada_fmt") or "—") or "").strip() or "—"
        for rt in item.get("rotas_top") or []:
            by_vid[rt["veiculo_id"]].append((riz_id, data_fmt, rt))

    blocos: list[str] = []
    for i, vid in enumerate(sorted(by_vid.keys())):
        segs = sorted(by_vid[vid], key=lambda x: (x[1], x[0]))
        placa = segs[0][2].get("placa") or "?"
        # Depois de </div>, sem \n\n o parser não trata a próxima linha como Markdown.
        prefix = "\n\n---\n\n" if i > 0 else ""
        blocos.append(f"{prefix}### Veículo {placa} (ID {vid})\n\n")
        for riz_id, data_fmt, rt in segs:
            blocos.append(f"**Entrega #{riz_id}** · {data_fmt}\n\n")
            blocos.append(_markdown_paradas_tabela_detalhada(rt.get("paradas") or []))
    return "".join(blocos).rstrip()


def _humanize_objetivo_sol(objetivos: set[str | None]) -> str:
    objs = {o for o in objetivos if o}
    if not objs:
        return "Otimizado (solução principal)"
    if len(objs) > 1:
        return "Otimizado (critérios distintos entre entregas)"
    o = next(iter(objs))
    ol = (o or "").lower()
    m = {
        "distancia": "Otimizado por distância",
        "prioridade": "Otimizado por prioridade",
        "ambos": "Otimizado por distância e prioridade",
        "equilibrada": "Otimizado (equilíbrio distância/prioridade)",
    }
    return m.get(ol, f"Otimizado ({o})")


def _build_exibicao_simplificada_rotas_periodo(rotas_enriquecidas: list[dict]) -> dict | None:
    """Layout Markdown com tabelas para o chat (Veículo / Data / Entregas / Solução)."""
    if not rotas_enriquecidas:
        return None
    agg: dict[int, dict[str, Any]] = {}
    for item in rotas_enriquecidas:
        riz_id = item["entrega"]["id"]
        data_fmt = (item["entrega"].get("data_programada_fmt") or "").strip() or "—"
        for rt in item["rotas_top"]:
            vid = rt["veiculo_id"]
            placa = rt.get("placa") or "?"
            od = rt.get("objetivo_destaque")
            if vid not in agg:
                agg[vid] = {
                    "placa": placa,
                    "veiculo_id": vid,
                    "riz_ids": set(),
                    "datas_locais": set(),
                    "objetivos": set(),
                }
            a = agg[vid]
            a["placa"] = placa
            a["riz_ids"].add(riz_id)
            a["datas_locais"].add(data_fmt)
            if od:
                a["objetivos"].add(od)

    blocos_txt: list[str] = []
    blocos_data: list[dict[str, Any]] = []
    for vid in sorted(agg.keys()):
        g = agg[vid]
        placa = g["placa"]
        ids_sorted = sorted(g["riz_ids"])
        ds = sorted(g["datas_locais"])
        data_val = ds[0] if len(ds) == 1 else ", ".join(ds)
        entregas_val = ", ".join(f"#{i}" for i in ids_sorted)
        sol = _humanize_objetivo_sol(g["objetivos"])

        block = (
            f"### Veículo {placa} (ID {vid})\n\n"
            f"| Campo | Valor |\n"
            f"|-------|-------|\n"
            f"| **Data** | {data_val} |\n"
            f"| **Entregas** | {entregas_val} |\n"
            f"| **Solução** | {sol} |"
        )
        roteiro_md = _markdown_itinerarios_por_veiculo(rotas_enriquecidas, vid)
        if roteiro_md:
            block += f"\n\n#### Roteiro (ordem de visita)\n\n{roteiro_md}"
        blocos_txt.append(block)
        blocos_data.append(
            {
                "veiculo_placa": placa,
                "veiculo_id": vid,
                "data_referencia": data_val,
                "ids_entrega_roteirização": ids_sorted,
                "solucao": sol,
            }
        )

    texto = "\n\n---\n\n".join(blocos_txt)
    return {"texto_formatado": texto, "blocos": blocos_data}


def _build_exibicao_simplificada_relatorio(ctx: dict) -> dict | None:
    """Monta Markdown compacto com as métricas-chave do relatório."""
    eficiencia = ctx.get("eficiencia") or {}
    economia = ctx.get("economia") or {}
    otimizacao = ctx.get("otimizacao") or {}

    entregas = eficiencia.get("total_roteirizacoes")
    paradas = eficiencia.get("total_paradas")
    dist_total = eficiencia.get("distancia_total_km")
    dist_media = eficiencia.get("distancia_media_km_por_rota")
    veiculos = economia.get("veiculos_utilizados")
    algoritmo = otimizacao.get("algoritmo", "—")
    objetivo = otimizacao.get("objetivo_solucao", "")

    rot_it_chk = ctx.get("rotas_itinerario")
    has_itinerario = isinstance(rot_it_chk, list) and len(rot_it_chk) > 0
    if entregas is None and paradas is None and dist_total is None and not has_itinerario:
        obs = (ctx.get("observacoes") or "").strip()
        bu = ctx.get("base_usada") or {}
        sem_entregas = bu.get("entregas_encontradas") == 0
        t_resp = ctx.get("tipo_resposta")
        if obs or sem_entregas or (t_resp in _RELATORIO_TIPO_RESPOSTAS):
            periodo_label = ""
            pc = ctx.get("periodo_considerado")
            if isinstance(pc, dict):
                periodo_label = pc.get("label") or ""
                if not periodo_label:
                    for sub in ("diario", "semanal"):
                        sub_pc = pc.get(sub)
                        if isinstance(sub_pc, dict) and sub_pc.get("label"):
                            periodo_label = sub_pc["label"]
                            break
            titulo = f"### Relatório — {periodo_label}" if periodo_label else "### Relatório"
            if obs:
                corpo = obs
            elif sem_entregas:
                corpo = "Nenhuma entrega encontrada para o período considerado."
            else:
                corpo = (
                    "Não foi possível montar a tabela de métricas para este período. "
                    "Verifique se existem roteirizações com solução salva no banco."
                )
            return {"texto_formatado": f"{titulo}\n\n{corpo}"}
        return None

    algo_str = algoritmo
    if objetivo:
        algo_str = f"{algoritmo} — {objetivo}"

    periodo_label = ""
    pc = ctx.get("periodo_considerado")
    if isinstance(pc, dict):
        periodo_label = pc.get("label") or ""
        if not periodo_label:
            for sub in ("diario", "semanal"):
                sub_pc = pc.get(sub)
                if isinstance(sub_pc, dict) and sub_pc.get("label"):
                    periodo_label = sub_pc["label"]
                    break

    titulo = f"### Relatório — {periodo_label}" if periodo_label else "### Relatório"

    rows: list[str] = []
    if entregas is not None:
        rows.append(f"| **Entregas** | {entregas} |")
    if paradas is not None:
        rows.append(f"| **Paradas** | {paradas} |")
    if dist_total is not None:
        rows.append(f"| **Distância total** | {dist_total} km |")
    if dist_media is not None:
        rows.append(f"| **Distância média/rota** | {dist_media} km |")
    if veiculos is not None:
        rows.append(f"| **Veículos utilizados** | {veiculos} |")
    rows.append(f"| **Algoritmo** | {algo_str} |")

    tabela = (
        "| Métrica | Valor |\n"
        "|---------|-------|\n"
        + "\n".join(rows)
    )

    texto = f"{titulo}\n\n{tabela}"
    rot_it = ctx.get("rotas_itinerario")
    if isinstance(rot_it, list) and rot_it:
        it_md = _markdown_itinerarios_rotas_enriquecidas(rot_it)
        if it_md:
            texto += (
                "\n\n---\n\n### Itinerários (ordem de visita por veículo)\n\n"
                + it_md
            )
    return {"texto_formatado": texto}


def _compose_relatorio_reply(ctx: dict) -> str:
    ex = ctx.get("exibicao_simplificada") or {}
    return ex.get("texto_formatado") or ""


def _build_exibicao_simplificada_instrucoes_motorista(ctx: dict) -> dict | None:
    """Monta Markdown com ordens de parada por veículo (manual do motorista)."""
    entregas_raw = ctx.get("entregas")
    if not entregas_raw or not isinstance(entregas_raw, list):
        return None
    vehicle_blocks = entregas_raw[0] if entregas_raw and isinstance(entregas_raw[0], list) else entregas_raw
    if not vehicle_blocks:
        return None

    periodo_label = ""
    pc = ctx.get("periodo_considerado")
    if isinstance(pc, dict):
        periodo_label = pc.get("label") or ""

    titulo = f"### Manual do Motorista — {periodo_label}" if periodo_label else "### Manual do Motorista"
    blocos: list[str] = [titulo]

    for i, vb in enumerate(vehicle_blocks):
        placa = vb.get("placa") or "—"
        vid = vb.get("veiculo_id") or "—"
        dist_m = vb.get("distancia_total_m")
        dist_km = f"{_distancia_km_from_m(dist_m)} km" if dist_m else "—"
        vel = vb.get("velocidade_media_kmh")

        sep = "\n\n---\n\n" if i > 0 else "\n"
        header = f"{sep}#### Veículo {vid} — Placa {placa}\n"
        info_rows = [
            f"| **Distância total** | {dist_km} |",
        ]
        if vel:
            info_rows.append(f"| **Velocidade média** | {vel} km/h |")

        info_table = (
            "| Info | Detalhe |\n"
            "|------|--------|\n"
            + "\n".join(info_rows)
        )

        paradas = vb.get("paradas") or []
        if not paradas:
            sem_paradas = (
                '<p style="color:#f59e0b;margin:0.35rem 0 0 0;font-weight:500;">'
                "Nenhuma parada neste roteiro."
                "</p>"
            )
            blocos.append(header + sem_paradas)
            continue

        paradas_md = _markdown_tabela_paradas_itinerario(paradas)
        blocos.append(
            header + info_table + "\n\n#### Paradas (ordem de visita)\n\n" + paradas_md
        )

    texto = "\n".join(blocos)
    return {"texto_formatado": texto}


# ---------------------------------------------------------------------------
# Map payload (PyDeck)
# ---------------------------------------------------------------------------


def _centroid_paradas_rotas_top(rtops: list[dict]) -> tuple[float, float] | None:
    lats: list[float] = []
    lons: list[float] = []
    for rt in rtops:
        for p in rt.get("paradas") or []:
            lat = _safe_coord_float(p.get("latitude"))
            lon = _safe_coord_float(p.get("longitude"))
            if lat is not None and lon is not None:
                lats.append(lat)
                lons.append(lon)
    if not lats:
        return None
    return sum(lats) / len(lats), sum(lons) / len(lons)


def _map_payload_for_chat_context(ctx: dict | None) -> dict | None:
    """
    Monta dados para o mapa PyDeck no chat (mesma lógica visual da roteirização).
    Mapa só para consultas de rotas (roteirização/paradas ordenadas), não para programação
    de entregas nem listagens de medicamentos.
    """
    if not ctx:
        return None
    t = ctx.get("tipo_resposta")
    if t != "rotas_periodo":
        return None
    rotas = ctx.get("rotas") or []
    if not rotas:
        return None
    layers: list[dict[str, Any]] = []
    insumos_merge: dict[str, dict[str, Any]] = {}
    for block in rotas:
        ent = block.get("entrega") or {}
        rtops = block.get("rotas_top") or []
        origem_lat = _safe_coord_float(ent.get("origem_lat"))
        origem_lon = _safe_coord_float(ent.get("origem_lon"))
        if origem_lat is None or origem_lon is None:
            cen = _centroid_paradas_rotas_top(rtops)
            if cen is not None:
                origem_lat, origem_lon = cen[0], cen[1]
            else:
                continue
        roteiros_norm: list[dict[str, Any]] = []
        has_any_stop = False
        for rt in rtops:
            paradas_norm: list[dict[str, Any]] = []
            for p in rt.get("paradas") or []:
                iid = p.get("insumo_id")
                if iid is None:
                    continue
                seq = p.get("ordem")
                if seq is None:
                    seq = p.get("sequencia")
                if seq is None:
                    continue
                paradas_norm.append({"sequencia": int(seq), "insumo_id": int(iid)})
                has_any_stop = True
                sk = str(iid)
                if sk not in insumos_merge:
                    lat = _safe_coord_float(p.get("latitude"))
                    lon = _safe_coord_float(p.get("longitude"))
                    insumos_merge[sk] = {
                        "latitude": lat,
                        "longitude": lon,
                        "remedio": p.get("remedio"),
                        "prioridade": p.get("prioridade"),
                    }
            paradas_norm.sort(key=lambda x: x["sequencia"])
            roteiros_norm.append({"veiculo_id": int(rt["veiculo_id"]), "paradas": paradas_norm})
        if not has_any_stop:
            continue
        rid = ent.get("id")
        label = f"Roteirização #{rid}" if rid is not None else "Rota"
        dp = ent.get("data_programada_fmt") or ""
        if dp and dp != "—":
            label = f"{label} · {dp}"
        layers.append(
            {
                "entrega_id": rid,
                "label": label,
                "origem_lat": origem_lat,
                "origem_lon": origem_lon,
                "roteiros": roteiros_norm,
            }
        )
    if not layers:
        return None
    return jsonable_encoder({"layers": layers, "insumos": insumos_merge})


# ---------------------------------------------------------------------------
# Reply helpers
# ---------------------------------------------------------------------------


def _maybe_reply_instrucoes_motorista(ctx: dict) -> ChatResponse | None:
    if ctx.get("tipo_resposta") != "instrucoes_motoristas":
        return None
    ex = ctx.get("exibicao_simplificada") or {}
    if not ex.get("texto_formatado"):
        return None
    return ChatResponse(
        reply=ex["texto_formatado"],
        map_payload=None,
    )


def _maybe_reply_relatorio_simplificado(ctx: dict) -> ChatResponse | None:
    t = ctx.get("tipo_resposta")
    if t not in _RELATORIO_TIPO_RESPOSTAS:
        return None
    ex = ctx.get("exibicao_simplificada") or {}
    if not ex.get("texto_formatado"):
        return None
    return ChatResponse(
        reply=_compose_relatorio_reply(ctx),
        map_payload=None,
    )


def _compose_rotas_periodo_reply(ctx: dict) -> str:
    ex = ctx.get("exibicao_simplificada") or {}
    return ex.get("texto_formatado") or ""


def _maybe_reply_lista_medicamentos(ctx: dict) -> ChatResponse | None:
    if ctx.get("tipo_resposta") != "lista_medicamentos":
        return None
    ex = ctx.get("exibicao_simplificada") or {}
    if not ex.get("texto_formatado"):
        return None
    return ChatResponse(reply=ex["texto_formatado"], map_payload=None)


def _maybe_reply_rotas_simplificado(ctx: dict) -> ChatResponse | None:
    t = ctx.get("tipo_resposta")
    if t not in ("rotas_periodo", "programacao_entregas"):
        return None
    ex = ctx.get("exibicao_simplificada") or {}
    if not ex.get("texto_formatado"):
        return None
    return ChatResponse(
        reply=_compose_rotas_periodo_reply(ctx),
        map_payload=_map_payload_for_chat_context(ctx),
    )


# ---------------------------------------------------------------------------
# Skip / Direct reply
# ---------------------------------------------------------------------------


def _should_skip_second_llm(ctx: dict) -> bool:
    t = ctx.get("tipo_resposta")
    if t == "lista_medicamentos":
        return True
    if t in ("rotas_minhas_sem_filtro", "rotas_minhas_placa_nao_encontrada", "rotas_veiculo_sem_filtro", "instrucoes_minhas_paradas_sem_filtro"):
        return True
    if t == "rotas_periodo":
        base_usada = ctx.get("base_usada") or {}
        if base_usada.get("entregas_encontradas") == 0:
            return True
    if t in _RELATORIO_TIPO_RESPOSTAS:
        return True
    if t == "instrucoes_motoristas":
        return True
    return False


def _format_filtro_veiculo_legivel(filtro: Any) -> str:
    if not filtro or not isinstance(filtro, dict):
        return ""
    vids = filtro.get("veiculo_ids")
    placa = filtro.get("placa")
    partes: list[str] = []
    if isinstance(vids, list) and vids:
        partes.append(f"veículo ID {', '.join(str(v) for v in vids)}")
    elif vids is not None and not isinstance(vids, list):
        partes.append(f"veículo ID {vids}")
    if placa:
        partes.append(f"placa {placa}")
    if partes:
        return " — ".join(partes)
    return ""


def _format_mensagem_com_veiculos_disponiveis(
    linha_intro: str,
    veiculos: list[dict[str, Any]],
) -> str:
    intro = linha_intro.strip()
    if not veiculos:
        return f"{intro}\n\n*Não há veículos cadastrados no sistema.*"
    lines = [
        intro,
        "",
        "**Veículos disponíveis no cadastro:**",
        "",
        "| ID | Placa |",
        "|----|-------|",
    ]
    for v in veiculos:
        vid = v.get("id")
        placa = v.get("placa")
        lines.append(f"| {vid} | {placa} |")
    return "\n".join(lines)


def _direct_reply_from_tool_ctx(ctx: dict) -> str | None:
    """Respostas determinísticas (sem segunda chamada à LLM)."""
    t = ctx.get("tipo_resposta")
    veiculos = ctx.get("veiculos_disponiveis")
    if not isinstance(veiculos, list):
        veiculos = []

    if t == "rotas_minhas_sem_filtro":
        intro = str(
            ctx.get("solicitacao")
            or "Informe o **ID** do veículo (ex.: `veiculo 1`) ou a **placa** para filtrar as rotas do seu veículo."
        )
        return _format_mensagem_com_veiculos_disponiveis(intro, veiculos)
    if t == "rotas_minhas_placa_nao_encontrada":
        intro = str(
            ctx.get("solicitacao")
            or "Não encontrei essa placa. Informe o **veiculo_id** ou confirme a placa cadastrada."
        )
        return _format_mensagem_com_veiculos_disponiveis(intro, veiculos)
    if t == "rotas_veiculo_sem_filtro":
        intro = str(
            ctx.get("solicitacao")
            or "Para a rota de um veículo específico, informe o **veiculo_id** ou a **placa** (ex.: veículo 1 ou placa ABC-1234)."
        )
        return _format_mensagem_com_veiculos_disponiveis(intro, veiculos)
    if t == "instrucoes_minhas_paradas_sem_filtro":
        intro = str(
            ctx.get("solicitacao")
            or "Para listar suas paradas, informe o **ID** do veículo (ex.: `veículo 1`) ou a **placa**."
        )
        return _format_mensagem_com_veiculos_disponiveis(intro, veiculos)

    if t == "rotas_periodo":
        base_usada = ctx.get("base_usada") or {}
        if base_usada.get("entregas_encontradas") != 0:
            return None

        corpo = "Não foram encontradas rotas para o período solicitado.\n\n"
        prox = ctx.get("proxima_rota_sugerida")
        if isinstance(prox, dict) and prox.get("data_programada_fmt"):
            corpo += (
                f"**Próxima rota programada** para este veículo: **{prox['data_programada_fmt']}** "
                f"(roteirização #{prox['roteirizacao_id']}).\n\n"
            )
        return corpo

    if t == "instrucoes_motoristas":
        ex = ctx.get("exibicao_simplificada") or {}
        if ex.get("texto_formatado"):
            return ex["texto_formatado"]
        entregas = ctx.get("entregas") or []
        if not entregas or (isinstance(entregas, list) and not any(entregas)):
            obs = ctx.get("observacoes") or "Nenhuma roteirização disponível no momento."
            return str(obs)
        return None

    return None


# ---------------------------------------------------------------------------
# UI redirect
# ---------------------------------------------------------------------------


def _should_direct_to_ui(lowered: str) -> bool:
    if "relatório" in lowered or "relatorio" in lowered:
        return False
    keywords = [
        "otimizar",
        "otimização",
        "otimiza",
        "gerar rota",
        "gera rota",
        "gerar rotas",
        "gera rotas",
        "criar rota",
        "criar rotas",
        "algoritmo",
        "algoritmo genético",
        "genético",
    ]
    if any(k in lowered for k in keywords):
        return True
    if re.search(r"\bga\b", lowered):
        return True
    if re.search(r"\brodar\b", lowered):
        return True
    return False


def _build_ui_instructions_message() -> str:
    return (
        "Para gerar rotas no sistema, use a **interface gráfica** (não o chat):\n\n"
        "| Passo | Ação |\n"
        "|:-----:|------|\n"
        "| 1 | Abra a página **Criar Roteirização** |\n"
        "| 2 | Selecione 1 ou mais **veículos** |\n"
        "| 3 | Selecione 1 ou mais **insumos** |\n"
        "| 4 | Clique em **Criar plano de entrega** |\n\n"
        "> O algoritmo genético pode levar alguns minutos dependendo da quantidade de veículos/insumos. "
        "Depois, abra **Entregas Otimizadas** para ver as rotas geradas."
    )


# ---------------------------------------------------------------------------
# Consultas ao banco
# ---------------------------------------------------------------------------


def _filter_roteirizacao_data_programada_no_periodo(period: Period):
    start_d, end_d = _period_local_date_bounds(period)
    return and_(
        Roteirizacao.data_programada.is_not(None),
        Roteirizacao.data_programada >= start_d,
        Roteirizacao.data_programada <= end_d,
    )


async def _get_latest_roteirizacao(db: AsyncSession) -> Roteirizacao | None:
    stmt = (
        select(Roteirizacao)
        .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
        .limit(1)
    )
    res = await db.execute(stmt)
    return res.scalars().first()


async def _get_roteirizacao_by_id(db: AsyncSession, roteirizacao_id: int) -> Roteirizacao | None:
    stmt = select(Roteirizacao).where(Roteirizacao.id == roteirizacao_id)
    res = await db.execute(stmt)
    return res.scalars().first()


async def _get_solucao_ranking_one(
    db: AsyncSession, roteirizacao_id: int
) -> Solucao | None:
    stmt = (
        select(Solucao)
        .where(
            Solucao.roteirizacao_id == roteirizacao_id,
            Solucao.ranking == 1,
            Solucao.algoritmo == SolucaoAlgoritmo.NSGA2,
        )
        .options(selectinload(Solucao.roteiros).selectinload(Roteiro.paradas))
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def _batch_solucoes_ranking_one(
    db: AsyncSession, roteirizacao_ids: list[int]
) -> dict[int, Solucao]:
    if not roteirizacao_ids:
        return {}
    stmt = (
        select(Solucao)
        .where(
            Solucao.roteirizacao_id.in_(roteirizacao_ids),
            Solucao.ranking == 1,
            Solucao.algoritmo == SolucaoAlgoritmo.NSGA2,
        )
        .options(selectinload(Solucao.roteiros).selectinload(Roteiro.paradas))
    )
    res = await db.execute(stmt)
    solucoes = list(res.scalars().all())
    return {s.roteirizacao_id: s for s in solucoes}


async def _next_data_programada_after_for_vehicle(
    db: AsyncSession,
    veiculo_id: int,
    after_local_date: date,
) -> dict[str, Any] | None:
    stmt = (
        select(Roteirizacao.id, Roteirizacao.data_programada)
        .join(
            Solucao,
            and_(
                Solucao.roteirizacao_id == Roteirizacao.id,
                Solucao.ranking == 1,
                Solucao.algoritmo == SolucaoAlgoritmo.NSGA2,
            ),
        )
        .join(Roteiro, Roteiro.solucao_id == Solucao.id)
        .where(
            Roteiro.veiculo_id == veiculo_id,
            Roteirizacao.data_programada.is_not(None),
            Roteirizacao.data_programada > after_local_date,
        )
        .order_by(Roteirizacao.data_programada.asc(), Roteirizacao.id.asc())
        .limit(1)
    )
    row = (await db.execute(stmt)).first()
    if not row:
        return None
    rid, dprog = row[0], row[1]
    if not dprog:
        return None
    return {
        "roteirizacao_id": rid,
        "data_programada": dprog.isoformat(),
        "data_programada_fmt": dprog.strftime("%d/%m/%Y"),
        "veiculo_id": veiculo_id,
    }


async def _list_veiculos_disponiveis(db: AsyncSession) -> list[dict[str, Any]]:
    stmt = select(Veiculo.id, Veiculo.placa).order_by(Veiculo.id)
    res = await db.execute(stmt)
    return [{"id": row[0], "placa": row[1]} for row in res.all()]


async def _resolve_veiculo_ids_by_placa(db: AsyncSession, placa: str) -> list[int]:
    placa_norm = _normalize_placa(placa)
    stmt = select(Veiculo.id).where(Veiculo.placa == placa_norm)
    res = await db.execute(stmt)
    return [row[0] for row in res.all()]


def _paradas_payload_for_roteiro(rot: Roteiro, insumo_map: dict[int, Insumo]) -> list[dict]:
    ordered = sorted(rot.paradas, key=lambda p: p.sequencia)
    out: list[dict] = []
    for p in ordered:
        ins = insumo_map.get(p.insumo_id)
        out.append(
            {
                "ordem": p.sequencia,
                "insumo_id": p.insumo_id,
                "remedio": ins.remedio if ins else None,
                "cidade": ins.cidade if ins else None,
                "prioridade": ins.prioridade if ins else None,
                "latitude": ins.latitude if ins else None,
                "longitude": ins.longitude if ins else None,
                "endereco": ((ins.endereco or "").strip() or None) if ins else None,
            }
        )
    return out


def _roteirizacao_label_operacional(riz: Roteirizacao) -> str:
    if riz.data_programada:
        return f"Roteirização #{riz.id} (data programada: {riz.data_programada:%d/%m/%Y})"
    return f"Roteirização #{riz.id} (sem data programada)"


# ---------------------------------------------------------------------------
# Contextos (montagem de payload JSON para LLM/resposta)
# ---------------------------------------------------------------------------


async def _enrich_relatorio_diario(
    db: AsyncSession,
    period: Period,
    entrega_limit: int,
) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(_filter_roteirizacao_data_programada_no_periodo(period))
        .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())
    if not roteirizacoes:
        return {}

    riz_ids = [r.id for r in roteirizacoes]
    sol_by_riz = await _batch_solucoes_ranking_one(db, riz_ids)

    insumo_ids: set[int] = set()
    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        for rot in sol.roteiros:
            for p in rot.paradas:
                insumo_ids.add(p.insumo_id)
    stmt_ins = select(Insumo).where(Insumo.id.in_(list(insumo_ids)))
    insumos = list((await db.execute(stmt_ins)).scalars().all()) if insumo_ids else []
    insumo_map = {i.id: i for i in insumos}

    dist_rows: list[float] = []
    fit_dist_rows: list[float] = []
    fit_prio_rows: list[float] = []
    prio_penalty_rows: list[float] = []
    por_veiculo: dict[int, list[float]] = defaultdict(list)
    por_prioridade: Counter[int] = Counter()
    por_medicamento: Counter[str] = Counter()
    algoritmos: set[str] = set()
    objetivos: set[str | None] = set()
    total_paradas = 0

    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        fit_dist_rows.append(sol.fitness_distancia)
        fit_prio_rows.append(sol.fitness_prioridade)
        algoritmos.add(sol.algoritmo.value if sol.algoritmo else "desconhecido")
        objetivos.add(sol.objetivo_destaque)
        for rot in sol.roteiros:
            dist_rows.append(rot.distancia_total_m)
            prio_penalty_rows.append(rot.prioridade_penalty)
            por_veiculo[rot.veiculo_id].append(_distancia_km_from_m(rot.distancia_total_m))
            for p in rot.paradas:
                total_paradas += 1
                ins = insumo_map.get(p.insumo_id)
                if ins:
                    por_prioridade[ins.prioridade] += 1
                    por_medicamento[ins.remedio] += 1

    if not dist_rows:
        return {}

    total_dist_km = sum(_distancia_km_from_m(d) for d in dist_rows)
    avg_dist_km = total_dist_km / len(dist_rows)

    eficiencia = {
        "total_roteirizacoes": len(roteirizacoes),
        "total_rotas": len(dist_rows),
        "total_paradas": total_paradas,
        "distancia_total_km": round(total_dist_km, 2),
        "distancia_media_km_por_rota": round(avg_dist_km, 2),
    }

    economia = {
        "veiculos_utilizados": len(por_veiculo),
        "por_veiculo": {
            vid: {
                "qtd_rotas": len(dists),
                "distancia_total_km": round(sum(dists), 2),
                "distancia_media_km": round(sum(dists) / len(dists), 2) if dists else 0,
            }
            for vid, dists in por_veiculo.items()
        },
        "por_prioridade": dict(por_prioridade),
        "medicamentos_distintos": len(por_medicamento),
    }

    avg_fit_dist = sum(fit_dist_rows) / len(fit_dist_rows) if fit_dist_rows else 0
    avg_fit_prio = sum(fit_prio_rows) / len(fit_prio_rows) if fit_prio_rows else 0

    otimizacao = {
        "algoritmo": ", ".join(sorted(algoritmos)) if algoritmos else "desconhecido",
        "objetivo_solucao": _humanize_objetivo_sol(objetivos),
        "fitness_distancia_medio": round(avg_fit_dist, 4),
        "fitness_prioridade_medio": round(avg_fit_prio, 4),
        "penalidade_prioridade_media": round(
            sum(prio_penalty_rows) / len(prio_penalty_rows), 4
        ) if prio_penalty_rows else 0,
    }

    return {
        "eficiencia": eficiencia,
        "economia": economia,
        "otimizacao": otimizacao,
    }


async def _attach_rotas_itinerario_relatorio(
    db: AsyncSession,
    ctx: dict,
    period_rotas: Period,
    entrega_limit: int = 40,
) -> None:
    """Anexa lista de rotas com paradas para a seção de itinerário no relatório simplificado."""
    r = await _context_for_routes_in_period(
        db,
        period_rotas,
        entrega_limit,
        veiculo_ids=None,
        filtro_explicito=None,
    )
    ctx["rotas_itinerario"] = r.get("rotas") or []


async def _execute_relatorio_tool(
    db: AsyncSession,
    period: Period,
    relatorio_tipo: str,
) -> dict:
    rt = (relatorio_tipo or "diario_semanal_combinado").strip().lower()
    if rt == "diario_semanal_combinado":
        start_d, end_d = _period_local_date_bounds(period)
        if start_d == end_d:
            wp = _period_from_tool_periodo("semana_corrente")
        else:
            wp = period
        daily_ctx = await _context_for_daily(db, wp, entrega_limit=30)
        weekly_ctx = await _context_for_week(db, wp, entrega_limit=30)
        ctx: dict = {
            "tipo_resposta": "relatorio_generico_diario_e_semanal",
            "periodo_considerado": {
                "diario": daily_ctx.get("periodo_considerado"),
                "semanal": weekly_ctx.get("periodo_considerado"),
            },
            "base_usada": {"diario": daily_ctx.get("base_usada"), "semanal": weekly_ctx.get("base_usada")},
            "metricas_diarias": daily_ctx.get("metricas_diarias", []),
            "metricas_semanal": weekly_ctx.get("metricas"),
        }
        enrichment = await _enrich_relatorio_diario(db, wp, entrega_limit=30)
        ctx.update(enrichment)
        await _attach_rotas_itinerario_relatorio(db, ctx, wp, 40)
    elif rt == "diario":
        ctx = await _context_for_daily(db, period, entrega_limit=30)
        ctx["tipo_resposta"] = "relatorio_diario"
        enrichment = await _enrich_relatorio_diario(db, period, entrega_limit=30)
        ctx.update(enrichment)
        await _attach_rotas_itinerario_relatorio(db, ctx, period, 40)
    elif rt == "semanal":
        ctx = await _context_for_week(db, period, entrega_limit=30)
        ctx["tipo_resposta"] = "relatorio_semanal"
        enrichment = await _enrich_relatorio_diario(db, period, entrega_limit=30)
        ctx.update(enrichment)
        await _attach_rotas_itinerario_relatorio(db, ctx, period, 40)
    elif rt in ("por_veiculo", "por_medicamento", "por_prioridade", "por_endereco"):
        ctx = await _context_for_report_breakdown(db, period, entrega_limit=40, relatorio_tipo=rt)
        enrichment = await _enrich_relatorio_diario(db, period, entrega_limit=40)
        ctx.update(enrichment)
        await _attach_rotas_itinerario_relatorio(db, ctx, period, 40)
    elif rt == "otimizacao_diaria":
        ctx = await _context_for_daily(db, period, entrega_limit=30)
        ctx["tipo_resposta"] = "relatorio_otimizacao_diaria"
        enrichment = await _enrich_relatorio_diario(db, period, entrega_limit=30)
        ctx.update(enrichment)
        await _attach_rotas_itinerario_relatorio(db, ctx, period, 40)
    elif rt == "otimizacao_semanal":
        ctx = await _context_for_week(db, period, entrega_limit=30)
        ctx["tipo_resposta"] = "relatorio_otimizacao_semanal"
        enrichment = await _enrich_relatorio_diario(db, period, entrega_limit=30)
        ctx.update(enrichment)
        await _attach_rotas_itinerario_relatorio(db, ctx, period, 40)
    else:
        ctx = await _context_for_week(db, period, entrega_limit=30)
        ctx["tipo_resposta"] = "relatorio_semanal"
        enrichment = await _enrich_relatorio_diario(db, period, entrega_limit=30)
        ctx.update(enrichment)
        await _attach_rotas_itinerario_relatorio(db, ctx, period, 40)

    simp = _build_exibicao_simplificada_relatorio(ctx)
    if simp is not None:
        ctx["exibicao_simplificada"] = simp
    return ctx


async def _context_for_delivery_stats(
    db: AsyncSession,
    period: Period,
    entrega_limit: int,
    veiculo_ids: list[int] | None,
    metrica: str | None,
) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(_filter_roteirizacao_data_programada_no_periodo(period))
        .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())
    if not roteirizacoes:
        return {
            "tipo_resposta": "estatisticas",
            "periodo_considerado": {"label": period.label},
            "base_usada": {
                "entregas_encontradas": 0,
                "intervalo_utc": (period.start_utc_naive.isoformat(), period.end_utc_naive.isoformat()),
            },
            "metricas": {},
        }

    riz_ids = [r.id for r in roteirizacoes]
    sol_by_riz = await _batch_solucoes_ranking_one(db, riz_ids)

    rows: list[dict] = []
    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        for rot in sol.roteiros:
            if veiculo_ids and rot.veiculo_id not in veiculo_ids:
                continue
            for p in sorted(rot.paradas, key=lambda x: x.sequencia):
                rows.append(
                    {
                        "roteirizacao_id": riz.id,
                        "data_programada": riz.data_programada,
                        "veiculo_id": rot.veiculo_id,
                        "sequencia": p.sequencia,
                        "insumo_id": p.insumo_id,
                    }
                )

    insumo_ids = {r["insumo_id"] for r in rows}
    stmt_insumos = select(Insumo).where(Insumo.id.in_(list(insumo_ids)))
    insumos = list((await db.execute(stmt_insumos)).scalars().all()) if insumo_ids else []
    insumo_map = {i.id: i for i in insumos}

    remedio_counts: Counter[str] = Counter()
    prio_counts: Counter[int] = Counter()
    alta_prio = 0
    for r in rows:
        ins = insumo_map.get(r["insumo_id"])
        if not ins:
            continue
        remedio_counts[ins.remedio] += 1
        prio_counts[ins.prioridade] += 1
        if ins.prioridade <= 1:
            alta_prio += 1

    rows_sorted = sorted(
        rows,
        key=lambda x: (x["data_programada"] or date.min, x["veiculo_id"], x["sequencia"]),
    )
    ultima = rows_sorted[-1] if rows_sorted else None
    ultima_ins = insumo_map.get(ultima["insumo_id"]) if ultima else None

    prio_rows = [r for r in rows_sorted if insumo_map.get(r["insumo_id"]) and insumo_map[r["insumo_id"]].prioridade <= 1]
    ultima_prio = prio_rows[-1] if prio_rows else None
    ultima_prio_ins = insumo_map.get(ultima_prio["insumo_id"]) if ultima_prio else None

    medicamento_top = remedio_counts.most_common(1)
    metric_payload = {
        "total_paradas": len(rows),
        "entregas_prioridade_baixa_numerica": alta_prio,
        "contagem_por_prioridade": dict(prio_counts),
        "medicamento_mais_frequente": medicamento_top[0] if medicamento_top else None,
        "ultima_entrega": (
            {
                "roteirizacao_id": ultima["roteirizacao_id"],
                "veiculo_id": ultima["veiculo_id"],
                "remedio": ultima_ins.remedio if ultima_ins else None,
                "local": _insumo_endereco_ou_coords(ultima_ins),
            }
            if ultima
            else None
        ),
        "ultima_entrega_prioridade_critica": (
            {
                "roteirizacao_id": ultima_prio["roteirizacao_id"],
                "veiculo_id": ultima_prio["veiculo_id"],
                "remedio": ultima_prio_ins.remedio if ultima_prio_ins else None,
                "local": _insumo_endereco_ou_coords(ultima_prio_ins),
            }
            if ultima_prio
            else None
        ),
        "metrica_solicitada": metrica or "resumo",
    }

    return {
        "tipo_resposta": "estatisticas",
        "periodo_considerado": {"label": period.label},
        "base_usada": {
            "entregas_encontradas": len(roteirizacoes),
            "entrega_ids": riz_ids,
            "intervalo_utc": (period.start_utc_naive.isoformat(), period.end_utc_naive.isoformat()),
            "filtro_veiculo_ids": veiculo_ids,
        },
        "metricas": metric_payload,
    }


async def _context_for_report_breakdown(
    db: AsyncSession,
    period: Period,
    entrega_limit: int,
    relatorio_tipo: str,
) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(_filter_roteirizacao_data_programada_no_periodo(period))
        .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())
    if not roteirizacoes:
        return {
            "tipo_resposta": "relatorio_breakdown",
            "periodo_considerado": {"label": period.label},
            "base_usada": {"entregas_encontradas": 0},
            "quebra": {},
        }

    riz_ids = [r.id for r in roteirizacoes]
    sol_by_riz = await _batch_solucoes_ranking_one(db, riz_ids)

    por_veiculo: dict[int, list[float]] = defaultdict(list)
    por_medicamento: Counter[str] = Counter()
    por_prioridade: Counter[int] = Counter()
    por_endereco: Counter[str] = Counter()

    insumo_ids: set[int] = set()
    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        for rot in sol.roteiros:
            for p in rot.paradas:
                insumo_ids.add(p.insumo_id)
    stmt_insumos = select(Insumo).where(Insumo.id.in_(list(insumo_ids)))
    insumos = list((await db.execute(stmt_insumos)).scalars().all()) if insumo_ids else []
    insumo_map = {i.id: i for i in insumos}

    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        for rot in sol.roteiros:
            por_veiculo[rot.veiculo_id].append(_distancia_km_from_m(rot.distancia_total_m))
            for p in rot.paradas:
                ins = insumo_map.get(p.insumo_id)
                if ins:
                    por_medicamento[ins.remedio] += 1
                    por_prioridade[ins.prioridade] += 1
                    key = (ins.endereco or "").strip() or (
                        f"{round(ins.latitude, 4)},{round(ins.longitude, 4)}"
                    )
                    por_endereco[key] += 1

    quebra: dict = {}
    if relatorio_tipo == "por_veiculo":
        quebra["por_veiculo"] = {
            vid: {
                "qtd_rotas_top": len(dists),
                "distancia_media_km": round(sum(dists) / len(dists), 2) if dists else 0,
            }
            for vid, dists in por_veiculo.items()
        }
    elif relatorio_tipo == "por_medicamento":
        quebra["por_medicamento"] = dict(por_medicamento.most_common(50))
    elif relatorio_tipo == "por_prioridade":
        quebra["por_prioridade"] = dict(por_prioridade)
    else:
        quebra["por_endereco"] = dict(por_endereco.most_common(50))

    return {
        "tipo_resposta": "relatorio_breakdown",
        "periodo_considerado": {"label": period.label},
        "base_usada": {
            "entregas_encontradas": len(roteirizacoes),
            "entrega_ids": riz_ids,
            "dimensao": relatorio_tipo,
        },
        "quebra": quebra,
    }


async def _context_for_routes_in_period(
    db: AsyncSession,
    period: Period,
    entrega_limit: int,
    veiculo_ids: list[int] | None,
    filtro_explicito: dict | None = None,
) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(_filter_roteirizacao_data_programada_no_periodo(period))
        .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())

    if not roteirizacoes:
        out_empty: dict[str, Any] = {
            "tipo_resposta": "rotas_periodo",
            "periodo_considerado": {"label": period.label},
            "base_usada": {
                "entregas_encontradas": 0,
                "intervalo_utc": (period.start_utc_naive.isoformat(), period.end_utc_naive.isoformat()),
            },
            "rotas": [],
            "filtro_explicito": filtro_explicito,
        }
        if veiculo_ids and len(veiculo_ids) == 1:
            _, end_d = _period_local_date_bounds(period)
            nxt = await _next_data_programada_after_for_vehicle(db, veiculo_ids[0], end_d)
            if nxt:
                out_empty["proxima_rota_sugerida"] = nxt
        return out_empty

    riz_ids = [r.id for r in roteirizacoes]
    sol_by_riz = await _batch_solucoes_ranking_one(db, riz_ids)

    insumo_ids: set[int] = set()
    veiculo_ids_used: set[int] = set()
    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        for rot in sol.roteiros:
            if veiculo_ids and rot.veiculo_id not in veiculo_ids:
                continue
            veiculo_ids_used.add(rot.veiculo_id)
            for p in rot.paradas:
                insumo_ids.add(p.insumo_id)

    stmt_veiculos = select(Veiculo).where(Veiculo.id.in_(list(veiculo_ids_used)))
    veiculos = list((await db.execute(stmt_veiculos)).scalars().all()) if veiculo_ids_used else []
    veiculo_map = {v.id: v for v in veiculos}

    stmt_insumos = select(Insumo).where(Insumo.id.in_(list(insumo_ids)))
    insumos = list((await db.execute(stmt_insumos)).scalars().all()) if insumo_ids else []
    insumo_map = {i.id: i for i in insumos}

    rotas_por_riz: dict[int, list[dict]] = {}
    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        for rot in sol.roteiros:
            if veiculo_ids and rot.veiculo_id not in veiculo_ids:
                continue
            v = veiculo_map.get(rot.veiculo_id)
            rotas_por_riz.setdefault(riz.id, []).append(
                {
                    "veiculo_id": rot.veiculo_id,
                    "placa": v.placa if v else None,
                    "ranking": sol.ranking,
                    "objetivo_destaque": sol.objetivo_destaque,
                    "distancia_total_km": _distancia_km_from_m(rot.distancia_total_m),
                    "fitness": sol.fitness_distancia,
                    "prioridade_fitness": sol.fitness_prioridade,
                    "prioridade_penalty_roteiro": rot.prioridade_penalty,
                    "velocidade_media_kmh": v.velocidade_media_kmh if v else None,
                    "paradas": _paradas_payload_for_roteiro(rot, insumo_map),
                }
            )

    rotas_enriquecidas = []
    for riz in roteirizacoes:
        rotas_enriquecidas.append(
            {
                "entrega": {
                    "id": riz.id,
                    "created_at": riz.created_at.isoformat(),
                    "data_programada": riz.data_programada.isoformat() if riz.data_programada else None,
                    "data_programada_fmt": (
                        riz.data_programada.strftime("%d/%m/%Y") if riz.data_programada else "—"
                    ),
                    "origem_lat": riz.origem_lat,
                    "origem_lon": riz.origem_lon,
                },
                "rotas_top": sorted(rotas_por_riz.get(riz.id, []), key=lambda x: x["veiculo_id"]),
            }
        )

    exib = _build_exibicao_simplificada_rotas_periodo(rotas_enriquecidas)
    out: dict[str, Any] = {
        "tipo_resposta": "rotas_periodo",
        "periodo_considerado": {"label": period.label},
        "base_usada": {
            "entregas_encontradas": len(roteirizacoes),
            "intervalo_utc": (period.start_utc_naive.isoformat(), period.end_utc_naive.isoformat()),
            "rotas_usadas": "solução ranking 1 por roteirização",
            "entrega_ids": riz_ids,
            "filtro_explicito": filtro_explicito,
        },
        "rotas": rotas_enriquecidas,
    }
    if exib:
        out["exibicao_simplificada"] = exib
    return out


async def _context_for_roteirizacao_driver(
    db: AsyncSession,
    riz: Roteirizacao,
    veiculo_ids_filter: list[int] | None = None,
) -> dict:
    sol = await _get_solucao_ranking_one(db, riz.id)
    if not sol or not sol.roteiros:
        return {
            "tipo_resposta": "instrucoes_motoristas",
            "periodo_considerado": {"label": f"Roteirização #{riz.id} (sem rotas)"},
            "base_usada": {"roteirizacao_id": riz.id, "rotas_encontradas": 0},
            "entregas": [],
        }

    roteiros = sol.roteiros
    if veiculo_ids_filter:
        vfilter_set = set(veiculo_ids_filter)
        roteiros = [r for r in roteiros if r.veiculo_id in vfilter_set]
        if not roteiros:
            return {
                "tipo_resposta": "instrucoes_motoristas",
                "periodo_considerado": {"label": _roteirizacao_label_operacional(riz)},
                "base_usada": {
                    "roteirizacao_id": riz.id,
                    "filtro_veiculo": veiculo_ids_filter,
                    "rotas_encontradas": 0,
                },
                "entregas": [],
                "observacoes": "Nenhum roteiro encontrado para o veículo informado nesta roteirização.",
            }

    all_veiculo_ids = sorted({r.veiculo_id for r in roteiros})
    insumo_ids: set[int] = set()
    for rot in roteiros:
        for p in rot.paradas:
            insumo_ids.add(p.insumo_id)

    stmt_veiculos = select(Veiculo).where(Veiculo.id.in_(all_veiculo_ids))
    veiculos = list((await db.execute(stmt_veiculos)).scalars().all())
    veiculo_map = {v.id: v for v in veiculos}

    if insumo_ids:
        stmt_insumos = select(Insumo).where(Insumo.id.in_(list(insumo_ids)))
        insumos = list((await db.execute(stmt_insumos)).scalars().all())
    else:
        insumos = []
    insumo_map = {i.id: i for i in insumos}

    stops_by_vehicle: list[dict] = []
    for rot in sorted(roteiros, key=lambda x: x.veiculo_id):
        v = veiculo_map.get(rot.veiculo_id)
        stops_by_vehicle.append(
            {
                "entrega_id": riz.id,
                "veiculo_id": rot.veiculo_id,
                "placa": v.placa if v else None,
                "ranking": sol.ranking,
                "distancia_total_m": rot.distancia_total_m,
                "fitness": sol.fitness_distancia,
                "prioridade_fitness": sol.fitness_prioridade,
                "prioridade_penalty_roteiro": rot.prioridade_penalty,
                "velocidade_media_kmh": v.velocidade_media_kmh if v else None,
                "paradas": _paradas_payload_for_roteiro(rot, insumo_map),
            }
        )

    ctx = {
        "tipo_resposta": "instrucoes_motoristas",
        "periodo_considerado": {
            "label": _roteirizacao_label_operacional(riz),
        },
        "base_usada": {"roteirizacao_id": riz.id, "rotas_usadas": "solução ranking 1"},
        "entregas": [stops_by_vehicle],
    }
    exib = _build_exibicao_simplificada_instrucoes_motorista(ctx)
    if exib:
        ctx["exibicao_simplificada"] = exib
    return ctx


async def _context_for_roteirizacao_summary(db: AsyncSession, riz: Roteirizacao) -> dict:
    sol = await _get_solucao_ranking_one(db, riz.id)
    rotas_top: list[dict] = []
    if sol:
        for rot in sorted(sol.roteiros, key=lambda x: x.veiculo_id):
            ordered = sorted(rot.paradas, key=lambda p: p.sequencia)
            rotas_top.append(
                {
                    "veiculo_id": rot.veiculo_id,
                    "ranking": sol.ranking,
                    "distancia_total_m": rot.distancia_total_m,
                    "fitness": sol.fitness_distancia,
                    "prioridade_fitness": sol.fitness_prioridade,
                    "prioridade_penalty_roteiro": rot.prioridade_penalty,
                    "insumo_ids_ordenados": [p.insumo_id for p in ordered],
                }
            )

    return {
        "tipo_resposta": "entrega_resumo",
        "periodo_considerado": {"label": _roteirizacao_label_operacional(riz)},
        "base_usada": {"roteirizacao_id": riz.id, "rotas_usadas": "solução ranking 1"},
        "entrega": {
            "id": riz.id,
            "created_at": riz.created_at.isoformat(),
            "data_programada": riz.data_programada.isoformat() if riz.data_programada else None,
        },
        "rotas_top": rotas_top,
    }


async def _context_for_week(db: AsyncSession, period: Period, entrega_limit: int) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(_filter_roteirizacao_data_programada_no_periodo(period))
        .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())

    if not roteirizacoes:
        return {
            "periodo_considerado": {"label": period.label},
            "base_usada": {"entregas_encontradas": 0, "intervalo": (period.start_utc_naive.isoformat(), period.end_utc_naive.isoformat())},
            "metricas": {},
        }

    riz_ids = [r.id for r in roteirizacoes]
    sol_by_riz = await _batch_solucoes_ranking_one(db, riz_ids)

    dist_rows: list[float] = []
    fit_rows: list[float] = []
    prio_rows: list[float] = []
    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        for rot in sol.roteiros:
            dist_rows.append(rot.distancia_total_m)
            fit_rows.append(sol.fitness_distancia)
            prio_rows.append(sol.fitness_prioridade)

    if not dist_rows:
        return {
            "periodo_considerado": {"label": period.label},
            "base_usada": {"entregas_encontradas": len(roteirizacoes), "rotas_usadas": "solução ranking 1 (nenhuma rota)"},
            "metricas": {},
        }

    avg_dist = sum(dist_rows) / len(dist_rows)
    avg_fitness = sum(fit_rows) / len(fit_rows)
    avg_prio_fit = sum(prio_rows) / len(prio_rows)

    return {
        "periodo_considerado": {"label": period.label},
        "base_usada": {
            "entregas_encontradas": len(roteirizacoes),
            "entrega_ids": riz_ids,
            "rotas_usadas": "solução ranking 1",
        },
        "metricas": {
            "qtd_entregas": len(roteirizacoes),
            "qtd_rotas_top": len(dist_rows),
            "distancia_media_m_top": round(avg_dist, 2),
            "fitness_medio_top": round(avg_fitness, 4),
            "prioridade_fitness_medio_top": round(avg_prio_fit, 4),
        },
    }


async def _context_for_daily(db: AsyncSession, period: Period, entrega_limit: int) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(_filter_roteirizacao_data_programada_no_periodo(period))
        .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())

    if not roteirizacoes:
        return {
            "periodo_considerado": {"label": period.label},
            "base_usada": {"entregas_encontradas": 0},
            "metricas_diarias": [],
            "observacoes": f"Nenhuma entrega encontrada para o período: {period.label}.",
        }

    riz_id_to_local_date: dict[int, date] = {}
    for riz in roteirizacoes:
        if riz.data_programada is not None:
            riz_id_to_local_date[riz.id] = riz.data_programada

    riz_ids = list(riz_id_to_local_date.keys())
    sol_by_riz = await _batch_solucoes_ranking_one(db, riz_ids)

    agg: dict[date, list[float]] = {}
    for riz in roteirizacoes:
        sol = sol_by_riz.get(riz.id)
        if not sol:
            continue
        d = riz_id_to_local_date.get(riz.id)
        if d is None:
            continue
        for rot in sol.roteiros:
            agg.setdefault(d, []).append(rot.distancia_total_m)

    start_local_date, end_local_date = _period_local_date_bounds(period)
    num_days = (end_local_date - start_local_date).days + 1
    metricas_diarias = []
    for i in range(num_days):
        d = start_local_date + timedelta(days=i)
        dists_dia = agg.get(d, [])
        if not dists_dia:
            metricas_diarias.append({"data": d.strftime("%d/%m"), "qtd_rotas_top": 0})
        else:
            avg_dist = sum(dists_dia) / len(dists_dia)
            metricas_diarias.append(
                {
                    "data": d.strftime("%d/%m"),
                    "qtd_rotas_top": len(dists_dia),
                        "distancia_media_m_top": round(avg_dist, 2),
                }
            )

    return {
        "periodo_considerado": {"label": period.label},
        "base_usada": {"entregas_encontradas": len(roteirizacoes), "rotas_usadas": "solução ranking 1"},
        "metricas_diarias": metricas_diarias,
    }


# ---------------------------------------------------------------------------
# Lista de medicamentos (cadastro)
# ---------------------------------------------------------------------------


async def _context_for_lista_medicamentos(
    db: AsyncSession,
    campos_extras: list[str] | None = None,
) -> dict:
    """
    Cadastro de insumos: por padrão só nomes distintos (`remedio`);
    com `campos_extras` (peso, volume, prioridade) monta tabela uma linha por insumo.
    """
    extras = list(campos_extras or [])
    if not extras:
        stmt = select(Insumo.remedio)
        rows = list((await db.execute(stmt)).scalars().all())
        names = sorted({(r or "").strip() for r in rows if r and (r or "").strip()})
        if not names:
            texto = "### Medicamentos cadastrados\n\n*Nenhum medicamento cadastrado no sistema.*"
        else:
            texto = "### Medicamentos cadastrados\n\n" + "\n".join(f"- {n}" for n in names)
        base_usada: dict[str, Any] = {"medicamentos_distintos": len(names)}
    else:
        stmt = select(Insumo).order_by(Insumo.remedio, Insumo.id)
        insumos = list((await db.execute(stmt)).scalars().all())
        if not insumos:
            texto = "### Medicamentos cadastrados\n\n*Nenhum medicamento cadastrado no sistema.*"
            base_usada = {"insumos_linhas": 0, "colunas": extras}
        else:
            headers: list[str] = ["Medicamento"]
            for key in extras:
                if key == "prioridade":
                    headers.append("Prioridade")
                elif key == "peso":
                    headers.append("Peso (g)")
                elif key == "volume":
                    headers.append("Volume (m³)")
            sep = "| " + " | ".join(["---"] * len(headers)) + " |"
            head = "| " + " | ".join(headers) + " |"
            body_lines: list[str] = []
            for ins in insumos:
                cells: list[str] = [(ins.remedio or "").strip() or "—"]
                for key in extras:
                    if key == "prioridade":
                        cells.append(_PRIORIDADE_LABEL.get(ins.prioridade, str(ins.prioridade)))
                    elif key == "peso":
                        cells.append("—" if ins.peso_gr is None else str(ins.peso_gr))
                    elif key == "volume":
                        cells.append("—" if ins.volume_m3 is None else str(ins.volume_m3))
                body_lines.append("| " + " | ".join(cells) + " |")
            texto = "### Medicamentos cadastrados\n\n" + "\n".join([head, sep] + body_lines)
            base_usada = {"insumos_linhas": len(insumos), "colunas": extras}
    return {
        "tipo_resposta": "lista_medicamentos",
        "periodo_considerado": {"label": "Cadastro de insumos"},
        "base_usada": base_usada,
        "exibicao_simplificada": {"texto_formatado": texto},
    }


# ---------------------------------------------------------------------------
# Execute logística tool
# ---------------------------------------------------------------------------


async def _execute_logistica_tool(db: AsyncSession, args: dict, user_input: str) -> dict:
    """Executa a tool `consultar_base_logistica` com base no banco."""
    lowered = _nfc_lower(user_input)
    intent = (args.get("intent") or "resumo_roteirizacao").strip().lower()
    periodo_key = (args.get("periodo") or "hoje").strip().lower()
    metrica = (args.get("metrica") or "resumo").strip().lower()
    relatorio_tipo = (args.get("relatorio_tipo") or "diario_semanal_combinado").strip().lower()

    veiculo_id_arg = args.get("veiculo_id")
    placa_arg = args.get("placa")
    riz_id_arg = args.get("roteirizacao_id")

    if intent == "lista_medicamentos":
        campos = _normalize_lista_medicamentos_campos(args.get("lista_medicamentos_campos"))
        if not campos:
            campos = _infer_campos_lista_medicamentos(lowered)
        return await _context_for_lista_medicamentos(db, campos if campos else None)

    period = _resolve_period_for_tool(args, user_input, periodo_key)

    entrega_from_text = _parse_entrega_id(lowered)
    if riz_id_arg is None and entrega_from_text is not None:
        riz_id_arg = entrega_from_text

    veiculo_ids: list[int] = []
    placa: str | None = None
    if isinstance(veiculo_id_arg, (int, float)) and not isinstance(veiculo_id_arg, bool):
        try:
            veiculo_ids = [int(veiculo_id_arg)]
        except (TypeError, ValueError):
            pass
    if isinstance(placa_arg, str) and placa_arg.strip():
        placa = _normalize_placa(placa_arg)

    vid_txt, placa_txt = _parse_vehicle_filter_from_text(user_input, lowered)
    if not veiculo_ids and vid_txt:
        veiculo_ids = vid_txt
    if not placa and placa_txt:
        placa = placa_txt

    if placa:
        resolved = await _resolve_veiculo_ids_by_placa(db, placa)
        if resolved:
            veiculo_ids = resolved

    if intent == "instrucoes_motorista":
        sub = args.get("_sub", "manual_completo")
        vfilter = veiculo_ids if veiculo_ids else None

        if riz_id_arg is not None:
            try:
                rid = int(riz_id_arg)
            except (TypeError, ValueError):
                rid = -1
            riz = await _get_roteirizacao_by_id(db, rid)
            if riz is None:
                return {
                    "tipo_resposta": "instrucoes_motoristas",
                    "periodo_considerado": {"label": f"Roteirização #{riz_id_arg}"},
                    "base_usada": {"roteirizacao_id": riz_id_arg, "status": "não encontrada"},
                    "entregas": [],
                }
            return await _context_for_roteirizacao_driver(db, riz, veiculo_ids_filter=vfilter)

        if sub == "minhas_paradas" and not vfilter:
            vlist = await _list_veiculos_disponiveis(db)
            return {
                "tipo_resposta": "instrucoes_minhas_paradas_sem_filtro",
                "periodo_considerado": {"label": period.label},
                "base_usada": {"entregas_encontradas": "preciso do veículo"},
                "solicitacao": (
                    "Para listar suas paradas, informe o **ID** do veículo "
                    "(ex.: `veículo 1`) ou a **placa**."
                ),
                "veiculos_disponiveis": vlist,
                "entregas": [],
            }

        if sub in ("paradas_periodo", "minhas_paradas"):
            stmt = (
                select(Roteirizacao)
                .where(_filter_roteirizacao_data_programada_no_periodo(period))
                .order_by(Roteirizacao.data_programada.desc().nulls_last(), Roteirizacao.id.desc())
                .limit(1)
            )
            riz = (await db.execute(stmt)).scalar_one_or_none()
            if riz is None:
                return {
                    "tipo_resposta": "instrucoes_motoristas",
                    "periodo_considerado": {"label": period.label},
                    "base_usada": {"entregas_encontradas": 0},
                    "entregas": [],
                    "observacoes": f"Nenhuma roteirização programada para o período ({period.label}).",
                }
            return await _context_for_roteirizacao_driver(db, riz, veiculo_ids_filter=vfilter)

        latest = await _get_latest_roteirizacao(db)
        if latest is None:
            return {
                "tipo_resposta": "instrucoes_motoristas",
                "periodo_considerado": {"label": "Sem dados de roteirizações no banco"},
                "base_usada": {"roteirizacao_id": None},
                "entregas": [],
                "observacoes": "Nenhuma roteirização foi criada ainda.",
            }
        return await _context_for_roteirizacao_driver(db, latest)

    if intent == "resumo_roteirizacao":
        if riz_id_arg is not None:
            try:
                rid = int(riz_id_arg)
            except (TypeError, ValueError):
                rid = -1
            riz = await _get_roteirizacao_by_id(db, rid)
            if riz is None:
                return {
                    "tipo_resposta": "entrega_especifica",
                    "periodo_considerado": {"label": f"Roteirização #{riz_id_arg}"},
                    "base_usada": {"roteirizacao_id": riz_id_arg, "status": "não encontrada"},
                    "entregas": [],
                }
            return await _context_for_roteirizacao_summary(db, riz)
        latest = await _get_latest_roteirizacao(db)
        if latest is None:
            return {
                "tipo_resposta": "pergunta_geral",
                "periodo_considerado": {"label": "Sem dados de roteirizações no banco"},
                "base_usada": {"roteirizacao_id": None},
                "entregas": [],
            }
        return await _context_for_roteirizacao_summary(db, latest)

    if intent == "sugestoes_melhoria":
        week_p = _period_from_tool_periodo("semana_corrente")
        wctx = await _context_for_week(db, week_p, entrega_limit=30)
        return {
            "tipo_resposta": "sugestoes_melhoria",
            "periodo_considerado": wctx.get("periodo_considerado"),
            "base_usada": wctx.get("base_usada"),
            "metricas": wctx.get("metricas"),
            "observacoes": "Sugira melhorias com base nas métricas (distância, fitness de prioridade) e na distribuição das paradas.",
        }

    if intent == "estatisticas":
        vfilter = veiculo_ids if veiculo_ids else None
        return await _context_for_delivery_stats(
            db, period, entrega_limit=80, veiculo_ids=vfilter, metrica=metrica
        )

    if intent == "relatorio":
        return await _execute_relatorio_tool(db, period, relatorio_tipo)

    if intent in ("rotas_minhas", "rotas_veiculo"):
        if intent == "rotas_veiculo" and not veiculo_ids and not placa:
            vlist = await _list_veiculos_disponiveis(db)
            return {
                "tipo_resposta": "rotas_veiculo_sem_filtro",
                "periodo_considerado": {"label": period.label},
                "base_usada": {"entregas_encontradas": "informe veiculo_id ou placa"},
                "solicitacao": "Para consultar a rota de um veículo, informe o `veiculo_id` ou a `placa` (cadastrada no sistema).",
                "veiculos_disponiveis": vlist,
                "rotas": [],
            }
        if intent == "rotas_minhas" and not veiculo_ids and not placa:
            vlist = await _list_veiculos_disponiveis(db)
            return {
                "tipo_resposta": "rotas_minhas_sem_filtro",
                "periodo_considerado": {"label": period.label},
                "base_usada": {
                    "entregas_encontradas": "preciso do veículo (veiculo_id ou placa) para filtrar minhas rotas"
                },
                "solicitacao": "Informe o `ID` do veículo (ex.: `veiculo 1`) ou a `placa` para filtrar suas rotas.",
                "veiculos_disponiveis": vlist,
                "rotas": [],
            }
        if placa and not veiculo_ids:
            vlist = await _list_veiculos_disponiveis(db)
            return {
                "tipo_resposta": "rotas_minhas_placa_nao_encontrada",
                "periodo_considerado": {"label": period.label},
                "base_usada": {"entregas_encontradas": "não avaliado (placa não encontrada)"},
                "solicitacao": f"Não encontrei nenhum `veículo` com a placa `{placa}`. Pode confirmar a `placa` ou informar o `veiculo_id`?",
                "veiculos_disponiveis": vlist,
                "rotas": [],
            }

    if intent not in ("rotas_todas", "programacao_entregas", "rotas_minhas", "rotas_veiculo"):
        latest = await _get_latest_roteirizacao(db)
        if latest is None:
            return {
                "tipo_resposta": "pergunta_geral",
                "periodo_considerado": {"label": "Sem dados de roteirizações no banco"},
                "base_usada": {"roteirizacao_id": None},
                "entregas": [],
            }
        return await _context_for_roteirizacao_summary(db, latest)

    vfinal = veiculo_ids if veiculo_ids else None
    route_limit = 80 if intent in ("rotas_todas", "programacao_entregas") else 20
    ctx = await _context_for_routes_in_period(
        db=db,
        period=period,
        entrega_limit=route_limit,
        veiculo_ids=vfinal,
        filtro_explicito={"veiculo_ids": vfinal, "placa": placa},
    )
    if intent == "programacao_entregas":
        ctx = dict(ctx)
        ctx["tipo_resposta"] = "programacao_entregas"
    return ctx


# ---------------------------------------------------------------------------
# Orquestração de alto nível
# ---------------------------------------------------------------------------


def _request_history_as_dicts(history: list | None) -> list[dict[str, str]] | None:
    """Converte lista de ChatMessage para lista de dicts."""
    if not history:
        return None
    return [{"role": m.role, "content": m.content} for m in history]


async def _run_logistica_and_reply(
    db: AsyncSession,
    *,
    user_input: str,
    args: dict,
    history: list[dict[str, str]] | None = None,
) -> ChatResponse:
    """Executa a tool e monta a resposta (direta ou via LLM com JSON)."""
    ctx = await _execute_logistica_tool(db=db, args=args, user_input=user_input)
    lista = _maybe_reply_lista_medicamentos(ctx)
    if lista is not None:
        return lista
    simp = _maybe_reply_rotas_simplificado(ctx)
    if simp is not None:
        return simp
    rel = _maybe_reply_relatorio_simplificado(ctx)
    if rel is not None:
        return rel
    mot = _maybe_reply_instrucoes_motorista(ctx)
    if mot is not None:
        return mot
    if _should_skip_second_llm(ctx):
        direct = _direct_reply_from_tool_ctx(ctx)
        if direct is not None:
            return ChatResponse(
                reply=direct,
                map_payload=_map_payload_for_chat_context(ctx),
            )
        return ChatResponse(
            reply="Não foi possível montar uma resposta. Tente informar veículo ou placa."
        )
    text = _llm_service.generate_llm_response(user_input, ctx, history=history)
    return ChatResponse(
        reply=text,
        map_payload=_map_payload_for_chat_context(ctx),
    )


async def process_chat_message(
    db: AsyncSession,
    user_input: str,
    history_raw: list | None,
) -> ChatResponse:
    """Ponto de entrada principal do serviço de chat — orquestra heurísticas, LLM e banco."""
    lowered = _nfc_lower(user_input)
    history = _request_history_as_dicts(history_raw)

    if _should_direct_to_ui(lowered):
        return ChatResponse(reply=_build_ui_instructions_message())

    lista_heur = _heuristic_lista_medicamentos_args(user_input)
    if lista_heur is not None:
        return await _run_logistica_and_reply(
            db, user_input=user_input, args=lista_heur, history=history
        )

    rel_heur = _heuristic_relatorio_args(user_input)
    if rel_heur is not None:
        return await _run_logistica_and_reply(
            db, user_input=user_input, args=rel_heur, history=history
        )

    mot_heur = _heuristic_instrucoes_motorista_args(user_input)
    if mot_heur is not None:
        return await _run_logistica_and_reply(
            db, user_input=user_input, args=mot_heur, history=history
        )

    heur = _heuristic_logistica_args(user_input)
    if heur is not None:
        return await _run_logistica_and_reply(
            db, user_input=user_input, args=heur, history=history
        )

    followup = _detect_followup_vehicle_input(user_input, history)
    if followup is not None:
        return await _run_logistica_and_reply(
            db, user_input=user_input, args=followup, history=history
        )

    followup_data = _detect_followup_date_input(user_input, history)
    if followup_data is not None:
        return await _run_logistica_and_reply(
            db, user_input=user_input, args=followup_data, history=history
        )

    async def _exec_tool(args: dict) -> dict:
        return await _execute_logistica_tool(db=db, args=args, user_input=user_input)

    text, tool_ctx = await _llm_service.generate_llm_response_with_tools(
        user_input,
        execute_tool=_exec_tool,
        skip_second_llm=_should_skip_second_llm,
        history=history,
    )

    lista2 = _maybe_reply_lista_medicamentos(tool_ctx)
    if lista2 is not None:
        return lista2
    simp = _maybe_reply_rotas_simplificado(tool_ctx)
    if simp is not None:
        return simp

    mot2 = _maybe_reply_instrucoes_motorista(tool_ctx)
    if mot2 is not None:
        return mot2

    if tool_ctx.get("tipo_resposta") == "sem_tool" and text:
        rel2 = _heuristic_relatorio_args(user_input)
        if rel2 is not None:
            return await _run_logistica_and_reply(
                db, user_input=user_input, args=rel2, history=history
            )
        heur2 = _heuristic_logistica_args(user_input)
        if heur2 is not None:
            return await _run_logistica_and_reply(
                db, user_input=user_input, args=heur2, history=history
            )
        return ChatResponse(reply=text)

    if text is None:
        direct = _direct_reply_from_tool_ctx(tool_ctx)
        if direct is not None:
            return ChatResponse(
                reply=direct,
                map_payload=_map_payload_for_chat_context(tool_ctx),
            )
        return ChatResponse(
            reply="Não foi possível montar uma resposta. Tente reformular com período e, se aplicável, veículo ou placa."
        )

    return ChatResponse(
        reply=text,
        map_payload=_map_payload_for_chat_context(tool_ctx),
    )
