"""Registre des moteurs IA et fabrique `get_engine`."""
from __future__ import annotations

from .base import Engine, EngineError, Reply, SimContext, Turn
from .claude import ClaudeEngine
from .gemini import GeminiEngine
from .local import LocalEngine
from .openai import OpenAIEngine

MOTEURS = {cls.name: cls for cls in (LocalEngine, ClaudeEngine, OpenAIEngine, GeminiEngine)}
MOTEUR_PAR_DEFAUT = LocalEngine.name


def lister_moteurs() -> list[dict]:
    return [{"id": c.name, "libelle": c.libelle, "cle_requise": c.cle_requise, "modele_defaut": c.modele_defaut,
             "defaut": c.name == MOTEUR_PAR_DEFAUT} for c in MOTEURS.values()]


def get_engine(nom: str, cle_api: str | None = None, modele: str | None = None, transport=None) -> Engine:
    try:
        cls = MOTEURS[nom]
    except KeyError:
        raise ValueError(f"Moteur inconnu : {nom}") from None
    return cls(cle_api=cle_api, modele=modele, transport=transport)


__all__ = ["Engine", "EngineError", "Reply", "SimContext", "Turn", "MOTEURS", "MOTEUR_PAR_DEFAUT",
           "get_engine", "lister_moteurs"]
