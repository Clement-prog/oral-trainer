"""Phase 5 — ancrage, micro-exercice 90 s et progression Shu-Ha-Ri (CDC §7, EF-50…54, CA-7)."""
from __future__ import annotations

from .referentiel import CRITERE_IDS, Referentiel, charger_referentiel
from .scoring import critere_le_plus_faible, noter

DUREE_S = 90
NIVEAUX = ("shu", "ha", "ri")
FENETRE = 3

CONSIGNES = {
    "clarte": "Reprenez votre message : conclusion dès la première phrase (BLUF), puis les étapes de la trame "
              "{trame}, zéro digression, phrases de moins de 25 mots.",
    "vocal": "Reprenez votre réponse en tenant un silence plein de 3 s après chaque idée, zéro béquille "
             "(« euh », « du coup », « en fait »), débit posé.",
    "impact": "Reformulez en positif : zéro négation directe, une image mentale, deux mots VAKOG, "
              "et le gain ou le coût de l'inaction.",
    "ecoute": "Rejouez votre réponse à la tactique adverse : nommez-la, posez une question ouverte "
              "(Comment, Qu'est-ce qui, Dans quelle mesure), aucune concession sans « si… alors ».",
    "posture": "Tenez une posture assertive : un « je » affirmatif, zéro excuse superflue, lexique d'exigence "
               "(substitutions lexicales), ton calme et ferme.",
}


def consigne(notes: dict[str, int], trame_nom: str, ref: Referentiel | None = None) -> dict:
    ref = ref or charger_referentiel()
    critere = critere_le_plus_faible(notes)
    return {"critere": critere, "nom": ref.critere(critere).nom, "note_avant": notes[critere],
            "consigne": CONSIGNES[critere].format(trame=trame_nom), "duree_s": DUREE_S}


def renoter(critere: str, texte: str, duree_ms: int | None, module_id: str, trame_id: str,
            ref: Referentiel | None = None) -> int:
    """EF-52 : seul le critère ciblé est re-noté, avec les mêmes heuristiques."""
    if critere not in CRITERE_IDS:
        raise ValueError(f"Critère inconnu : {critere}")
    tours = [{"locuteur": "apprenant", "texte": texte, "duree_ms": duree_ms}]
    return noter(tours, module_id, trame_id, ref).notes[critere]


def nouveau_niveau(niveau: str, totaux: list[int], derniere: dict[str, int] | None = None) -> str:
    """EF-54 sur les 3 dernières évaluations `simulation` (ordre chronologique), un niveau à la fois."""
    if niveau not in NIVEAUX:
        raise ValueError(f"Niveau inconnu : {niveau}")
    if len(totaux) < FENETRE:
        return niveau
    moyenne = sum(totaux[-FENETRE:]) / FENETRE
    rang = NIVEAUX.index(niveau)
    if moyenne < 10:
        return NIVEAUX[max(0, rang - 1)]
    if niveau == "shu" and moyenne >= 14:
        return "ha"
    if niveau == "ha" and moyenne >= 17 and (derniere is None or min(derniere[c] for c in CRITERE_IDS) >= 3):
        return "ri"
    return niveau


RECOMMANDATIONS = {
    "shu": "Shu : appliquez la trame à la lettre, sans improviser. Rejouez le même module.",
    "ha": "Ha : adaptez la trame au profil. Changez de profil d'interlocuteur ou montez la pression.",
    "ri": "Ri : incarnez l'échange. Passez en Confrontation ou enchaînez un autre module.",
}
