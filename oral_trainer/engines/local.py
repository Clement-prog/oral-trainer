"""Moteur « simulation » : local, sans clé, sans réseau, déterministe (P4, EF-05).

Banque minimale de répliques par tactique ; le Lot D l'enrichira (module × profil × tour).
"""
from __future__ import annotations

import random
import re

from ..parametres import planifier_tactique
from .base import Reply, SimContext, Turn, numero_tour

STYLE_PROFIL = {
    "securitaire": "Avant d'aller plus loin, j'ai besoin de garanties. ",
    "econome": "Parlons chiffres. ",
    "orgueilleux": "À mon niveau, je n'ai pas de temps à perdre. ",
    "exclusif": "Ce que vous me décrivez, je l'ai déjà vu ailleurs. ",
    "affectif": "Je vous écoute, mais j'ai besoin de sentir que vous me comprenez. ",
    "pragmatique": "Allons droit au but. ",
    "paranoiaque": "Hmm. ",
    "manipulateur": "Si je vous suis bien, ",
}

BANQUE = {
    "question_ouverte": [
        "Comment voyez-vous concrètement la suite, par rapport à « {enjeu} » ?",
        "Qu'est-ce qui vous fait penser que c'est la bonne approche ?",
        "Dans quelle mesure cela change-t-il quelque chose pour moi ?",
    ],
    "demande_precision": [
        "Précisez. Qu'entendez-vous exactement par là ?",
        "C'est flou. Donnez-moi un exemple concret.",
    ],
    "effet_miroir": ["… {miroir} ?"],
    "interruption": [
        "Je vous arrête tout de suite : où voulez-vous en venir ?",
        "Pardon de vous couper, mais ça ne répond pas à ma question.",
    ],
    "silence": ["… (silence de 4 secondes)"],
    "objection_prix": [
        "C'est trop cher. Vos concurrents font la même chose pour moins.",
        "À ce prix-là, je ne vois pas comment le justifier en interne.",
    ],
    "preuve_chiffree": [
        "Vous avez des chiffres ? Sinon c'est du vent.",
        "Combien, exactement, et sur quel délai ?",
    ],
    "effet_columbo": [
        "Ah, juste une dernière chose avant de conclure : il faudrait revoir les conditions de départ.",
    ],
    "ultimatum": ["Vous avez jusqu'à vendredi. Après, c'est non."],
    "faux_dilemme": ["Soit vous baissez votre prix, soit on arrête là. Choisissez."],
    "proces_intention": ["Vous cherchez surtout à placer votre solution, pas à régler mon problème."],
    "cadrage_accusatoire": ["Avouez que votre proposition est bancale depuis le début."],
}


def _miroir(historique: list[Turn]) -> str:
    dernier = next((t.texte for t in reversed(historique) if t.locuteur == "apprenant"), "")
    mots = re.findall(r"[\wÀ-ÿ'’-]+", dernier)
    return " ".join(mots[-3:]) if mots else "c'est-à-dire"


class LocalEngine:
    name = "simulation"
    libelle = "Simulation locale (sans clé)"
    cle_requise = False
    modele_defaut = None

    def __init__(self, cle_api: str | None = None, modele: str | None = None, transport=None):
        self.modele = None

    def reply(self, contexte: SimContext, historique: list[Turn]) -> Reply:
        tour = max(numero_tour(historique), 1)
        tactique = planifier_tactique(contexte.pression, tour, contexte.seance_id)
        rng = random.Random(f"local:{contexte.seance_id}:{tour}")
        gabarit = rng.choice(BANQUE[tactique])
        texte = gabarit.format(enjeu=contexte.enjeu, miroir=_miroir(historique))
        if tactique not in ("effet_miroir", "silence"):
            texte = STYLE_PROFIL.get(contexte.profil_id, "") + texte
        return Reply(texte, tactique)

    def __repr__(self) -> str:
        return "LocalEngine()"
