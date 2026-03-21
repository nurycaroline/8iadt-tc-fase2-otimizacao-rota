import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends  # type: ignore
from sqlalchemy import select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore
from sqlalchemy.orm import selectinload  # type: ignore

from app.api.dependencies import get_db
from app.api.schemas.chat import ChatRequest, ChatResponse
from app.db.models import Insumo, Roteiro, Roteirizacao, Solucao, Veiculo
from app.llm import LLMService

router = APIRouter(prefix="/chat", tags=["chat"])
llm_service = LLMService()


@router.get("")
async def get():
    return {
        "message": "Olá, eu sou o assistente de otimização de rotas. Em breve poderei ajudá-lo com informações sobre entregas e insumos.",
    }


@router.post("", response_model=ChatResponse)
async def post(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    user_input = request.message.strip()
    lowered = user_input.lower()

    # Se o usuário quer gerar/otimizar rotas AGORA, orienta via UI (sem chamar LLM/GA).
    if _should_direct_to_ui(lowered):
        return ChatResponse(reply=_build_ui_instructions_message())

    ctx = await _build_chat_context(db=db, user_input=user_input, lowered=lowered)

    # Alguns casos pedem esclarecimento ao usuário; nesses casos retornamos direto,
    # sem passar pela LLM.
    if ctx.get("tipo_resposta") == "rotas_minhas_sem_filtro":
        solicitacao = ctx.get("solicitacao", "Preciso que você informe seu `veiculo_id` ou sua `placa`.")
        reply = solicitacao
        return ChatResponse(reply=reply)

    if ctx.get("tipo_resposta") == "rotas_minhas_placa_nao_encontrada":
        solicitacao = ctx.get("solicitacao", "Preciso que você informe seu `veiculo_id` ou a `placa` correta.")
        reply = solicitacao
        return ChatResponse(reply=reply)

    # Se não houver dados (rotas vazias no período), responder diretamente (sem LLM).
    if ctx.get("tipo_resposta") == "rotas_periodo":
        base_usada = ctx.get("base_usada") or {}
        entregas_encontradas = base_usada.get("entregas_encontradas", None)
        if entregas_encontradas == 0:
            periodo = (ctx.get("periodo_considerado") or {}).get("label", "N/A")
            filtro = ctx.get("filtro_explicito") or (base_usada.get("filtro_explicito") if isinstance(base_usada, dict) else None)
            base_descr = base_usada.get("intervalo_utc") or base_usada.get("entregas_encontradas")
            if filtro:
                base_intervalo = base_usada.get("intervalo_utc")
                if isinstance(base_intervalo, tuple):
                    base_descr = f"intervalo UTC {base_intervalo[0]} a {base_intervalo[1]}"
                else:
                    base_descr = base_usada.get("intervalo_utc") or base_usada.get("entregas_encontradas")
                reply = (
                    f"Não foram encontradas rotas no sistema para o filtro solicitado.\n\n"
                    f"---\n1) Período considerado: {periodo}\n"
                    f"2) Base usada: {base_descr}\n"
                    f"Filtro: {filtro}"
                )
            else:
                base_intervalo = base_usada.get("intervalo_utc")
                if isinstance(base_intervalo, tuple):
                    base_descr = f"intervalo UTC {base_intervalo[0]} a {base_intervalo[1]}"
                else:
                    base_descr = base_usada.get("intervalo_utc") or base_usada.get("entregas_encontradas")
                reply = (
                    f"Não foram encontradas rotas programadas para o período solicitado.\n\n"
                    f"---\n1) Período considerado: {periodo}\n"
                    f"2) Base usada: {base_descr}"
                )
            return ChatResponse(reply=reply)

    response = llm_service.generate_llm_response(user_input, ctx)
    return ChatResponse(reply=response)


def _should_direct_to_ui(lowered: str) -> bool:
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
        "ga",
        "ga ",
        "rodar",
    ]
    return any(k in lowered for k in keywords)


def _build_ui_instructions_message() -> str:
    return (
        "Para gerar rotas no sistema, você precisa fazer isso pela UI (não pelo chat):\n\n"
        "1) Abra a página `Criar Entrega`.\n"
        "2) Selecione 1 ou mais `veículos`.\n"
        "3) Selecione 1 ou mais `insumos`.\n"
        "4) Clique em `Criar rota`.\n\n"
        "O algoritmo genético pode levar alguns minutos dependendo da quantidade de veículos/insumos. "
        "Depois, abra `Entregas Otimizadas` para ver as rotas geradas."
        "\n\n1) Período considerado: N/A (orientação de interface)\n"
        "2) Base usada: instruções da UI/páginas do sistema (sem consulta ao banco nem ao LLM)."
    )


@dataclass(frozen=True)
class Period:
    label: str
    start_utc_naive: datetime
    end_utc_naive: datetime


def _sao_paulo_now() -> datetime:
    return datetime.now(ZoneInfo("America/Sao_Paulo"))


def _start_end_for_week_seg_dom(local_day: date) -> tuple[date, date]:
    monday = local_day - timedelta(days=local_day.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def _period_from_local_dates(start_local: date, end_local: date, label: str) -> Period:
    tz = ZoneInfo("America/Sao_Paulo")
    start_local_dt = datetime.combine(start_local, time.min, tzinfo=tz)
    end_local_dt = datetime.combine(end_local, time.max, tzinfo=tz)
    start_utc = start_local_dt.astimezone(timezone.utc).replace(tzinfo=None)
    end_utc = end_local_dt.astimezone(timezone.utc).replace(tzinfo=None)
    return Period(label=label, start_utc_naive=start_utc, end_utc_naive=end_utc)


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
        # Caso genérico: semanal da semana corrente (Seg–Dom)
        start_local = week_monday
        end_local = week_sunday
        label = f"Semana corrente (Seg–Dom): {start_local:%d/%m} a {end_local:%d/%m}"

    return _period_from_local_dates(start_local, end_local, label)


def _parse_entrega_id(lowered: str) -> int | None:
    """Interpreta ID de roteirização a partir de texto do usuário (ex.: entrega #1)."""
    m = re.search(r"entrega\s*#?\s*(\d+)", lowered)
    if not m:
        return None
    return int(m.group(1))


async def _get_latest_roteirizacao(db: AsyncSession) -> Roteirizacao | None:
    stmt = select(Roteirizacao).order_by(Roteirizacao.created_at.desc()).limit(1)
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
        .where(Solucao.roteirizacao_id == roteirizacao_id, Solucao.ranking == 1)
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
        )
        .options(selectinload(Solucao.roteiros).selectinload(Roteiro.paradas))
    )
    res = await db.execute(stmt)
    solucoes = list(res.scalars().all())
    return {s.roteirizacao_id: s for s in solucoes}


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
                "prioridade": ins.prioridade if ins else None,
                "latitude": ins.latitude if ins else None,
                "longitude": ins.longitude if ins else None,
            }
        )
    return out


async def _build_chat_context(db: AsyncSession, user_input: str, lowered: str) -> dict:
    is_report = "relatorio" in lowered or "relatório" in lowered or "relatorio semanal" in lowered or "relatório semanal" in lowered
    is_driver_instructions = "motorista" in lowered or "instrução" in lowered or "instrucoes" in lowered
    entrega_id = _parse_entrega_id(lowered)
    is_routes_query = _is_routes_query_request(lowered)
    is_my_routes = _is_my_routes_request(lowered)

    # Instruções para motoristas: última roteirização, solução ranking 1.
    if is_driver_instructions and entrega_id is None:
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

    # Roteirização específica (texto do usuário ainda pode dizer "entrega #N")
    if entrega_id is not None:
        riz = await _get_roteirizacao_by_id(db, entrega_id)
        if riz is None:
            return {
                "tipo_resposta": "entrega_especifica",
                "periodo_considerado": {"label": f"Roteirização #{entrega_id}"},
                "base_usada": {"roteirizacao_id": entrega_id, "status": "não encontrada"},
                "entregas": [],
            }
        if is_driver_instructions:
            return await _context_for_roteirizacao_driver(db, riz)
        return await _context_for_roteirizacao_summary(db, riz)

    # Relatórios
    if is_report:
        period = _parse_period(lowered)
        # Regra: se o usuário não especificar "semana passada/dessa semana/a partir de hoje",
        # responda com diário + semanal da semana corrente (Seg–Dom).
        unspecified_period = not any(
            phrase in lowered
            for phrase in ["semana passada", "dessa semana", "semana corrente", "semana atual", "essa semana", "a partir de hoje"]
        )
        now_local_date = _sao_paulo_now().date()
        week_monday, week_sunday = _start_end_for_week_seg_dom(now_local_date)
        week_period = _period_from_local_dates(
            week_monday,
            week_sunday,
            f"Semana corrente (Seg–Dom): {week_monday:%d/%m} a {week_sunday:%d/%m}",
        )
        if unspecified_period:
            daily_ctx = await _context_for_daily(db, week_period, entrega_limit=30)
            weekly_ctx = await _context_for_week(db, week_period, entrega_limit=30)
            return {
                "tipo_resposta": "relatorio_generico_diario_e_semanal",
                "periodo_considerado": {"diario": daily_ctx.get("periodo_considerado"), "semanal": weekly_ctx.get("periodo_considerado")},
                "base_usada": {"diario": daily_ctx.get("base_usada"), "semanal": weekly_ctx.get("base_usada")},
                "metricas_diarias": daily_ctx.get("metricas_diarias", []),
                "metricas_semanal": weekly_ctx.get("metricas"),
            }

        weekly_ctx = await _context_for_week(db, period, entrega_limit=30)
        return {
            "tipo_resposta": "relatorio_semanal",
            "periodo_considerado": weekly_ctx.get("periodo_considerado"),
            "base_usada": weekly_ctx.get("base_usada"),
            "metricas": weekly_ctx.get("metricas"),
        }

    # Rotas (ex.: "quais as minhas rotas de hoje/amanhã/semana que vem")
    if is_routes_query and entrega_id is None:
        period = _parse_routes_period(lowered)
        veiculo_ids, placa = _parse_vehicle_filter_from_text(user_input, lowered)
        if is_my_routes and not veiculo_ids and not placa:
            return {
                "tipo_resposta": "rotas_minhas_sem_filtro",
                "periodo_considerado": {"label": period.label},
                "base_usada": {"entregas_encontradas": "preciso do veículo (veiculo_id ou placa) para filtrar minhas rotas"},
                "solicitacao": "Você pode me dizer o `ID` do veículo (ex.: `veiculo 1`) ou a `placa` do veículo?",
                "rotas": [],
            }

        veiculo_ids_final = veiculo_ids
        if placa:
            # Se forneceu placa, tenta resolver para id.
            veiculo_ids_final = await _resolve_veiculo_ids_by_placa(db=db, placa=placa)
            if not veiculo_ids_final:
                return {
                    "tipo_resposta": "rotas_minhas_placa_nao_encontrada",
                    "periodo_considerado": {"label": period.label},
                    "base_usada": {"entregas_encontradas": "não avaliado (placa não encontrada)"},
                    "solicitacao": f"Não encontrei nenhum `veículo` com a placa `{placa}`. Pode confirmar a `placa` ou informar o `veiculo_id`?",
                    "rotas": [],
                }

        return await _context_for_routes_in_period(
            db=db,
            period=period,
            entrega_limit=20,
            veiculo_ids=veiculo_ids_final,
            filtro_explicito={"veiculo_ids": veiculo_ids_final, "placa": placa},
        )

    # Caso geral: última roteirização, solução ranking 1.
    latest = await _get_latest_roteirizacao(db)
    if latest is None:
        return {
            "tipo_resposta": "pergunta_geral",
            "periodo_considerado": {"label": "Sem dados de roteirizações no banco"},
            "base_usada": {"roteirizacao_id": None},
            "entregas": [],
        }
    return await _context_for_roteirizacao_summary(db, latest)


def _is_routes_query_request(lowered: str) -> bool:
    # Exemplos: "quais as minhas rotas de hoje", "rotas amanhã", "rotas de semana que vem"
    return ("rotas" in lowered or "rota" in lowered) and (
        "hoje" in lowered or "amanhã" in lowered or "manha" in lowered or "ontem" in lowered or "semana" in lowered
    )


def _is_my_routes_request(lowered: str) -> bool:
    # Não existe "motorista" no banco; tratamos "minhas" como filtro pelo veículo do usuário.
    return "minhas" in lowered or "meu" in lowered or "minha" in lowered


def _parse_routes_period(lowered: str) -> Period:
    now_local_date = _sao_paulo_now().date()
    week_monday, week_sunday = _start_end_for_week_seg_dom(now_local_date)
    # Próxima semana (Seg-Dom)
    next_week_monday = week_monday + timedelta(days=7)
    next_week_sunday = next_week_monday + timedelta(days=6)
    # Semana passada
    prev_week_monday = week_monday - timedelta(days=7)
    prev_week_sunday = prev_week_monday + timedelta(days=6)

    if "amanhã" in lowered or "manha" in lowered:
        d = now_local_date + timedelta(days=1)
        return _period_from_local_dates(d, d, f"Amanhã (America/Sao_Paulo): {d:%d/%m}")

    if "ontem" in lowered:
        d = now_local_date - timedelta(days=1)
        return _period_from_local_dates(d, d, f"Ontem (America/Sao_Paulo): {d:%d/%m}")

    if "semana que vem" in lowered or "semana seguinte" in lowered or "semana da próxima" in lowered or "próxima semana" in lowered or "proxima semana" in lowered:
        return _period_from_local_dates(next_week_monday, next_week_sunday, f"Semana que vem (Seg–Dom): {next_week_monday:%d/%m} a {next_week_sunday:%d/%m}")

    if "semana passada" in lowered:
        return _period_from_local_dates(prev_week_monday, prev_week_sunday, f"Semana passada (Seg–Dom): {prev_week_monday:%d/%m} a {prev_week_sunday:%d/%m}")

    # "hoje" padrão
    return _period_from_local_dates(now_local_date, now_local_date, f"Hoje (America/Sao_Paulo): {now_local_date:%d/%m}")


def _parse_vehicle_filter_from_text(user_input: str, lowered: str) -> tuple[list[int], str | None]:
    veiculo_ids: list[int] = []
    placa: str | None = None

    # tenta extrair veiculo_id: "veiculo 1" / "veículo 1"
    m = re.search(r"(ve[íi]culo|veiculo)\s*#?\s*(\d+)", lowered)
    if m:
        veiculo_ids.append(int(m.group(2)))

    # Também aceita explicitamente "id 1" / "ID 1" como filtro do veiculo.
    if not veiculo_ids:
        m_id = re.search(r"\b(id)\s*#?\s*(\d+)\b", lowered)
        if m_id:
            veiculo_ids.append(int(m_id.group(2)))

    # tenta extrair placa em variações:
    # "ABC-1234", "ABC 1234", "ABC1234", "ABC - 1234"
    m_placa = re.search(r"\b([A-Za-z]{3})\s*-?\s*(\d{4})\b", user_input)
    if m_placa:
        placa_raw = f"{m_placa.group(1)}{m_placa.group(2)}"
        placa = _normalize_placa(placa_raw)

    return veiculo_ids, placa


async def _resolve_veiculo_ids_by_placa(db: AsyncSession, placa: str) -> list[int]:
    placa_norm = _normalize_placa(placa)
    stmt = select(Veiculo.id).where(Veiculo.placa == placa_norm)
    res = await db.execute(stmt)
    ids = [row[0] for row in res.all()]
    return ids


def _normalize_placa(placa: str) -> str:
    """
    Normaliza entrada do usuário para comparar com `Veiculo.placa` no banco.
    Ex.: " abc - 1234 " -> "ABC-1234"
    Ex.: "ABC1234" -> "ABC-1234"
    """
    s = (placa or "").strip().upper()
    if not s:
        return s

    # Remove espaços.
    s = re.sub(r"\s+", "", s)

    # Se já contém hífen, garante formato ABC-1234 (remove outros caracteres extras ao redor).
    m = re.match(r"^([A-Z]{3})-?(\d{4})$", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}"

    # Fallback: remove tudo que não for A-Z ou 0-9 e tenta novamente.
    s2 = re.sub(r"[^A-Z0-9]", "", s)
    m2 = re.match(r"^([A-Z]{3})(\d{4})$", s2)
    if m2:
        return f"{m2.group(1)}-{m2.group(2)}"

    return s


async def _context_for_routes_in_period(
    db: AsyncSession,
    period: Period,
    entrega_limit: int,
    veiculo_ids: list[int] | None,
    filtro_explicito: dict | None = None,
) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(
            Roteirizacao.created_at >= period.start_utc_naive,
            Roteirizacao.created_at <= period.end_utc_naive,
        )
        .order_by(Roteirizacao.created_at.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())

    if not roteirizacoes:
        return {
            "tipo_resposta": "rotas_periodo",
            "periodo_considerado": {"label": period.label},
            "base_usada": {
                "entregas_encontradas": 0,
                "intervalo_utc": (period.start_utc_naive.isoformat(), period.end_utc_naive.isoformat()),
            },
            "rotas": [],
            "filtro_explicito": filtro_explicito,
        }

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
                    "distancia_total_km": rot.distancia_total_km,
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
                    "status": riz.status,
                    "created_at": riz.created_at.isoformat(),
                },
                "rotas_top": sorted(rotas_por_riz.get(riz.id, []), key=lambda x: x["veiculo_id"]),
            }
        )

    return {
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


async def _context_for_roteirizacao_driver(db: AsyncSession, riz: Roteirizacao) -> dict:
    sol = await _get_solucao_ranking_one(db, riz.id)
    if not sol or not sol.roteiros:
        return {
            "tipo_resposta": "instrucoes_motoristas",
            "periodo_considerado": {"label": f"Roteirização #{riz.id} (sem rotas)"},
            "base_usada": {"roteirizacao_id": riz.id, "rotas_encontradas": 0},
            "entregas": [],
        }

    veiculo_ids = sorted({r.veiculo_id for r in sol.roteiros})
    insumo_ids: set[int] = set()
    for rot in sol.roteiros:
        for p in rot.paradas:
            insumo_ids.add(p.insumo_id)

    stmt_veiculos = select(Veiculo).where(Veiculo.id.in_(veiculo_ids))
    veiculos = list((await db.execute(stmt_veiculos)).scalars().all())
    veiculo_map = {v.id: v for v in veiculos}

    if insumo_ids:
        stmt_insumos = select(Insumo).where(Insumo.id.in_(list(insumo_ids)))
        insumos = list((await db.execute(stmt_insumos)).scalars().all())
    else:
        insumos = []
    insumo_map = {i.id: i for i in insumos}

    stops_by_vehicle: list[dict] = []
    for rot in sorted(sol.roteiros, key=lambda x: x.veiculo_id):
        v = veiculo_map.get(rot.veiculo_id)
        stops_by_vehicle.append(
            {
                "entrega_id": riz.id,
                "veiculo_id": rot.veiculo_id,
                "placa": v.placa if v else None,
                "ranking": sol.ranking,
                "distancia_total_km": rot.distancia_total_km,
                "fitness": sol.fitness_distancia,
                "prioridade_fitness": sol.fitness_prioridade,
                "prioridade_penalty_roteiro": rot.prioridade_penalty,
                "velocidade_media_kmh": v.velocidade_media_kmh if v else None,
                "paradas": _paradas_payload_for_roteiro(rot, insumo_map),
            }
        )

    return {
        "tipo_resposta": "instrucoes_motoristas",
        "periodo_considerado": {
            "label": f"Roteirização #{riz.id} (created_at: {riz.created_at:%d/%m/%Y})"
        },
        "base_usada": {"roteirizacao_id": riz.id, "rotas_usadas": "solução ranking 1"},
        "entregas": [stops_by_vehicle],
    }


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
                    "distancia_total_km": rot.distancia_total_km,
                    "fitness": sol.fitness_distancia,
                    "prioridade_fitness": sol.fitness_prioridade,
                    "prioridade_penalty_roteiro": rot.prioridade_penalty,
                    "insumo_ids_ordenados": [p.insumo_id for p in ordered],
                }
            )

    return {
        "tipo_resposta": "entrega_resumo",
        "periodo_considerado": {"label": f"Roteirização #{riz.id} (created_at: {riz.created_at:%d/%m/%Y})"},
        "base_usada": {"roteirizacao_id": riz.id, "rotas_usadas": "solução ranking 1"},
        "entrega": {
            "id": riz.id,
            "status": riz.status,
            "created_at": riz.created_at.isoformat(),
        },
        "rotas_top": rotas_top,
    }


async def _context_for_week(db: AsyncSession, period: Period, entrega_limit: int) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(
            Roteirizacao.created_at >= period.start_utc_naive,
            Roteirizacao.created_at <= period.end_utc_naive,
        )
        .order_by(Roteirizacao.created_at.desc())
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
            dist_rows.append(rot.distancia_total_km)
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
            "distancia_media_km_top": round(avg_dist, 2),
            "fitness_medio_top": round(avg_fitness, 4),
            "prioridade_fitness_medio_top": round(avg_prio_fit, 4),
        },
    }


async def _context_for_daily(db: AsyncSession, period: Period, entrega_limit: int) -> dict:
    stmt_riz = (
        select(Roteirizacao)
        .where(
            Roteirizacao.created_at >= period.start_utc_naive,
            Roteirizacao.created_at <= period.end_utc_naive,
        )
        .order_by(Roteirizacao.created_at.desc())
        .limit(entrega_limit)
    )
    roteirizacoes = list((await db.execute(stmt_riz)).scalars().all())

    tz = ZoneInfo("America/Sao_Paulo")

    if not roteirizacoes:
        return {
            "periodo_considerado": {"label": period.label},
            "base_usada": {"entregas_encontradas": 0},
            "metricas_diarias": [],
        }

    riz_id_to_local_date: dict[int, date] = {}
    for riz in roteirizacoes:
        dt_local = riz.created_at.replace(tzinfo=timezone.utc).astimezone(tz)
        riz_id_to_local_date[riz.id] = dt_local.date()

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
            agg.setdefault(d, []).append(rot.distancia_total_km)

    start_local_date = period.start_utc_naive.replace(tzinfo=timezone.utc).astimezone(tz).date()
    metricas_diarias = []
    for i in range(7):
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
                    "distancia_media_km_top": round(avg_dist, 2),
                }
            )

    return {
        "periodo_considerado": {"label": period.label},
        "base_usada": {"entregas_encontradas": len(roteirizacoes), "rotas_usadas": "solução ranking 1"},
        "metricas_diarias": metricas_diarias,
    }
