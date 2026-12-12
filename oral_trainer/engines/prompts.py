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


def prompt_debrief(contexte: SimContext, resume: dict, referentiel: Referentiel | None = None) -> str:
    """Consigne du coach (phase 4) : qualitatif seulement, sortie JSON stricte (EF-42/43/44).

    `resume` : {"total", "notes": {critere: note}, "trame", "priorite", "defauts": [str]} calculé par `scoring.py`.
    """
    ref = referentiel or charger_referentiel()
    module = ref.module(contexte.module_id)
    profil = ref.profil(contexte.profil_id)
    notes = ", ".join(f"{ref.critere(c).nom} {n}/4" for c, n in resume["notes"].items())
    substitutions = " ; ".join(f"« {s.interdit} » → « {s.recommande[0]} »" for s in ref.substitutions)
    return "\n".join([
        "Tu es le coach d'Oral Trainer : direct, chirurgical, exigeant, sans complaisance mais constructif. "
        "Aucune formule de politesse.",
        f"Module : {module.nom}. Interlocuteur : {profil.nom}. Enjeu : « {contexte.enjeu} ».",
        f"Trame attendue : {resume['trame']}. Béquilles à purger : {', '.join(ref.bequilles)}.",
        f"Substitutions lexicales : {substitutions}. Zéro négation directe.",
        f"Notes FIXÉES par le moteur de notation (ne les modifie pas, ne renote rien) : {notes} ; "
        f"total {resume['total']}/20. Priorité : {resume['priorite']}.",
        "Défauts détectés : " + ("; ".join(resume.get("defauts") or []) or "aucun") + ".",
        "Réponds UNIQUEMENT par un objet JSON valide, sans texte autour, au format exact :",
        '{"synthese": "2 phrases max", '
        '"reformulations": [{"original": "verbatim exact de l\'apprenant", "reformulation": "version d\'élite", '
        '"regle": "règle du référentiel appliquée"}, … exactement 3 …], '
        '"commentaires": {"clarte": "1 phrase", "vocal": "…", "impact": "…", "ecoute": "…", "posture": "…"}}',
        "Chaque « original » doit être cité mot pour mot depuis les répliques APPRENANT. "
        "Les reformulations sont en français oral, sans béquille, sans négation directe, sans mot proscrit.",
    ])
