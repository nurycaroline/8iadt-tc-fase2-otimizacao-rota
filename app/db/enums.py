"""Database-facing enumerations."""

from __future__ import annotations

from enum import StrEnum


class RoteirizacaoStatus(StrEnum):
    """Lifecycle of a roteirização optimization run."""

    PENDENTE = "pendente"
    EXECUTANDO = "executando"
    CONCLUIDA = "concluida"
    FALHA = "falha"
