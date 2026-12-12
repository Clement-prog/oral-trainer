"""Interface commune des moteurs IA (`docs/ARCHITECTURE.md` §4.3)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SimContext:
    """Contexte d'une séance transmis au moteur (issu du `ProfilSeance`)."""
    seance_id: int
    module_id: str
    profil_id: str
    pression: str
    enjeu: str
    trame_id: str
    niveau: str = "shu"


@dataclass(frozen=True)
class Turn:
    locuteur: str  # "apprenant" | "interlocuteur"
    texte: str
    tactique: str | None = None


@dataclass(frozen=True)
class Reply:
    texte: str
    tactique: str


class EngineError(Exception):
    """Échec d'un moteur distant. Le message est neutre et ne contient jamais la clé."""

    def __init__(self, message: str, bascule: str = "simulation"):
        super().__init__(message)
        self.message = message
        self.bascule = bascule


class Engine(Protocol):
    name: str
    libelle: str
    cle_requise: bool

    def reply(self, contexte: SimContext, historique: list[Turn]) -> Reply:
        """Réplique de l'interlocuteur ; `historique` se termine par le tour de l'apprenant."""
        ...


def numero_tour(historique: list[Turn]) -> int:
    """Rang (1-based) de la réplique à produire = nombre de tours apprenant."""
    return sum(1 for t in historique if t.locuteur == "apprenant")
