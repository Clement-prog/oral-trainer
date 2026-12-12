"""Paramètres de parcours issus du cahier des charges (table 3.2, table 5.3).

Les identifiants référencés (modules, profils, trames) sont validés contre
`REFERENTIEL_PEDAGOGIQUE.md` par `tests/test_referentiel.py`.
"""
from __future__ import annotations

import random

PRESSIONS = ("bienveillant", "exigeant", "confrontation")
PRESSION_LIBELLES = {"bienveillant": "Bienveillant", "exigeant": "Exigeant", "confrontation": "Confrontation"}

# Valeurs par défaut par module (CDC table 3.2, première ligne de chaque module).
TRAME_PAR_MODULE = {"m1": "bluf", "m2": "pitch", "m3": "samba", "m4": "psb", "m5": "calm", "m6": "poe"}
PROFIL_PAR_MODULE = {
    "m1": "pragmatique", "m2": "pragmatique", "m3": "econome", "m4": "securitaire",
    "m5": "orgueilleux", "m6": "manipulateur",
}
PRESSION_PAR_MODULE = {
    "m1": "exigeant", "m2": "bienveillant", "m3": "exigeant", "m4": "exigeant",
    "m5": "confrontation", "m6": "confrontation",
}

# CDC 5.3 : un tour de déstabilisation tous les N tours.
FREQUENCE_DESTABILISATION = {"bienveillant": 3, "exigeant": 2, "confrontation": 1}

TACTIQUE_NEUTRE = "question_ouverte"
_BIENVEILLANT = ("question_ouverte", "demande_precision", "effet_miroir")
_EXIGEANT = _BIENVEILLANT + ("interruption", "silence", "objection_prix", "preuve_chiffree")
_CONFRONTATION = _EXIGEANT + (
    "effet_columbo", "ultimatum", "faux_dilemme", "proces_intention", "cadrage_accusatoire",
)
TACTIQUES_PAR_PRESSION = {"bienveillant": _BIENVEILLANT, "exigeant": _EXIGEANT, "confrontation": _CONFRONTATION}

TACTIQUE_LIBELLES = {
    "question_ouverte": "question ouverte (Comment, Qu'est-ce qui, Dans quelle mesure)",
    "demande_precision": "demande de précision sur un point flou",
    "effet_miroir": "effet miroir : répéter sur un ton interrogatif les 2–3 derniers mots clés",
    "interruption": "interruption franche au milieu de l'argument",
    "silence": "silence de 4 secondes, sans relancer",
    "objection_prix": "objection sur le prix ou le coût",
    "preuve_chiffree": "exiger une preuve chiffrée",
    "effet_columbo": "effet Columbo : rouvrir un point qu'on croyait acquis au moment de conclure",
    "ultimatum": "ultimatum avec échéance",
    "faux_dilemme": "faux dilemme (enfermer dans deux options)",
    "proces_intention": "procès d'intention",
    "cadrage_accusatoire": "cadrage accusatoire",
}


def planifier_tactique(pression: str, tour: int, graine: object) -> str:
    """Tactique déterministe de l'interlocuteur pour le tour `tour` (1-based).

    Même (pression, tour, graine) → même tactique, quel que soit le moteur.
    """
    if pression not in TACTIQUES_PAR_PRESSION:
        raise ValueError(f"Pression inconnue : {pression}")
    if tour < 1 or tour % FREQUENCE_DESTABILISATION[pression] != 0:
        return TACTIQUE_NEUTRE
    options = [t for t in TACTIQUES_PAR_PRESSION[pression] if t != TACTIQUE_NEUTRE]
    return random.Random(f"{graine}:{tour}").choice(options)
