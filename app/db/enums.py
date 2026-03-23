"""Database-facing enumerations."""

from __future__ import annotations

from enum import StrEnum


class RoteirizacaoStatus(StrEnum):
    """Lifecycle of a roteirização optimization run."""

    PENDENTE = "pendente"
    EXECUTANDO = "executando"
    CONCLUIDA = "concluida"
    FALHA = "falha"


class SolucaoAlgoritmo(StrEnum):
    """Which optimizer produced this solution row."""

    NSGA2 = "nsga2"
    TSP = "tsp"
