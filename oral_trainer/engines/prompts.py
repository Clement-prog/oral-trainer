"""Gabarits de prompts système (persona de l'interlocuteur)."""
from __future__ import annotations

from ..parametres import PRESSION_LIBELLES, TACTIQUE_LIBELLES
from ..referentiel import Referentiel, charger_referentiel
from .base import SimContext


def prompt_interlocuteur(contexte: SimContext, tactique: str, referentiel: Referentiel | None = None) -> str:
    ref = referentiel or charger_referentiel()
    module = ref.module(contexte.module_id)
    profil = ref.profil(contexte.profil_id)
    return "\n".join([
        "Tu incarnes l'interlocuteur d'une simulation d'entraînement à la prise de parole à forts enjeux.",
        f"Module : {module.nom} ({module.description}).",
        f"Profil psychologique : {profil.nom} — sensible à : {profil.calibrage}.",
        f"Niveau de pression : {PRESSION_LIBELLES[contexte.pression]}.",
        f"Enjeu de l'apprenant : « {contexte.enjeu} ».",
        f"Tactique imposée pour ce tour : {TACTIQUE_LIBELLES[tactique]}.",
        "Règles : réponds en français, à l'oral, en 1 à 3 phrases, sans didascalie ni liste. "
        "Reste dans ton rôle : tu n'es pas le coach, tu ne donnes aucun conseil ni aucune note.",
    ])
