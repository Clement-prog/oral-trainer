"""Phase 3 — paramètres de simulation (CDC §5.1, EF-30) et réplique d'ouverture. Logique pure."""
from __future__ import annotations

import random

# CDC 5.1 : durée cible totale (s) et nombre de tours de l'interlocuteur (moteur local).
DUREE_S = {"m1": 270, "m2": 40, "m3": 240, "m4": 180, "m5": 180, "m6": 300}
TOURS_MAX = {"m1": 3, "m2": 2, "m3": 5, "m4": 4, "m5": 4, "m6": 6}
SEUIL_ALERTE = 0.8
SILENCE_PLEIN_MS = 3000

OUVERTURES = {
    "m1": ["Question imprévue : en une phrase, où en êtes-vous sur « {enjeu} » ?",
           "On vous donne la parole maintenant : qu'est-ce que vous retenez de « {enjeu} » ?"],
    "m2": ["Vous avez 10 secondes. Qu'est-ce que vous faites, exactement ?",
           "Présentez-vous. Vous avez 10 secondes, pas une de plus."],
    "m3": ["J'ai 4 minutes. Pourquoi êtes-vous là ?",
           "Allez-y, je vous écoute. Qu'est-ce que vous savez de notre situation ?"],
    "m4": ["Franchement, je ne vois pas pourquoi on changerait ce qui marche. Convainquez-moi.",
           "Votre projet « {enjeu} », j'ai des doutes. Expliquez-moi."],
    "m5": ["Je n'ai pas le temps pour ça. Qu'est-ce que vous voulez encore ?",
           "Vous venez me parler de quoi, au juste ?"],
    "m6": ["Soyons clairs : votre prix est trop élevé. Qu'est-ce que vous proposez ?",
           "Votre concurrent est 20 % moins cher. Je vous écoute."],
}


def parametres(module_id: str) -> dict:
    duree = DUREE_S[module_id]
    return {"duree_s": duree, "alerte_s": int(duree * SEUIL_ALERTE), "tours_max": TOURS_MAX[module_id],
            "silence_plein_ms": SILENCE_PLEIN_MS}


def ouverture(seance: dict) -> str:
    """Réplique d'ouverture déterministe (graine = id de séance)."""
    rng = random.Random(f"ouverture:{seance['id']}")
    return rng.choice(OUVERTURES[seance["module_id"]]).format(enjeu=seance["enjeu"].rstrip(". "))


def fin_suggeree(module_id: str, tours: list[dict]) -> bool:
    """Vrai quand l'apprenant a répondu au nombre de tours prévu pour le module."""
    return sum(1 for t in tours if t["locuteur"] == "apprenant") >= TOURS_MAX[module_id]
