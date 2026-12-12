"""Phase 2 — cadrage & préparation stratégique (CDC §4, EF-20…26). Logique pure.

Tout le contenu pédagogique provient du référentiel (trames, profils, VAKOG, substitutions) ;
seuls les guides d'étapes et les exemples sont des gabarits locaux.
"""
from __future__ import annotations

from .parametres import PRESSION_LIBELLES, TACTIQUE_LIBELLES, TACTIQUE_NEUTRE, TACTIQUES_PAR_PRESSION
from .referentiel import Referentiel, charger_referentiel
from .scoring import MODELES_TRAME, RATIO_CIBLE, enjeu_inline

DUREE_BRIEF_S = 60
REGLE_NEGATION = ("Zéro négation directe : remplacez « N'ayez pas peur » par « Gardez le cap sur votre horizon "
                  "de sérénité ». Dites ce qui est visé, jamais ce qui est à éviter.")
PROTOCOLE_AMP = ("Protocole AMP : double inspiration nasale, longue expiration buccale, ancrage des deux pieds au "
                 "sol, recadrage du trac en énergie mobilisatrice. Une maladresse = une prise manquée : Next Play.")
EQUILIBRE_VAKOG = "Équilibre en public : 30 % Visuel / 30 % Auditif / 30 % Kinesthésique / 10 % Olfactif-Gustatif."

# Troisième levier de calibrage (complète les 2 leviers du référentiel, EF-21).
CONSIGNE_PROFIL = {
    "securitaire": "Citez un précédent vérifiable et un filet de sécurité.",
    "econome": "Chiffrez le coût de l'inaction avant le prix.",
    "orgueilleux": "Posture basse sur la forme (« Expliquez-moi pour que je comprenne »), intraitable sur le fond.",
    "exclusif": "Offrez la primeur : ce qu'il sera le premier à voir.",
    "affectif": "Nommez la qualité du lien avant le contenu.",
    "pragmatique": "Trois phrases maximum, un gain de temps chiffré.",
    "paranoiaque": "Phrases ultra-courtes, uniquement des faits vérifiables.",
    "manipulateur": "Verrouillez par écrit, factuel et contractuel ; zéro concession gratuite.",
}

NEGOCIATION = {
    "batna": "BATNA / MESORE : connaissez votre meilleure solution de repli avant d'entrer.",
    "regle": "Zéro concession gratuite : « Si vous acceptez X, alors nous pourrons envisager Y ».",
    "silence": "Après chaque proposition : silence de 4 secondes. Celui qui le rompt concède.",
    "columbo": "Effet Columbo : si un point acquis est rouvert, rouvrez tout l'accord depuis zéro.",
}


def _guide_etapes(ref: Referentiel, trame_id: str) -> list[str]:
    trame = ref.trame(trame_id)
    if trame_id == "bluf":
        return ["Message clé en une phrase (votre conclusion).", "Une preuve ou une raison.",
                "Prochaine étape datée."]
    if trame_id == "pitch":
        return ["Ma mission est d'aider [Cible]…", "…à [Résultat tangible]…",
                "…pour qu'elle puisse [Image mentale]…", "…sans [Contrainte redoutée]."]
    return list(trame.etapes)


def construire(seance: dict, ref: Referentiel | None = None) -> dict:
    """Contenu de cadrage pour une séance (`module_id`, `profil_id`, `pression`, `enjeu`, `trame_id`, `niveau`)."""
    ref = ref or charger_referentiel()
    trame = ref.trame(seance["trame_id"])
    profil = ref.profil(seance["profil_id"])
    niveau = seance.get("niveau", "shu")
    etapes = _guide_etapes(ref, trame.id)
    exemple = MODELES_TRAME.get(trame.id, MODELES_TRAME["bluf"]).format(enjeu=enjeu_inline(seance["enjeu"]))

    if niveau == "ri":
        presentation = {"mode": "rappel", "rappel": f"{trame.nom} : " + " → ".join(etapes)}
    else:
        presentation = {"mode": "detaille" if niveau == "shu" else "variantes", "etapes": etapes}
        if niveau == "ha":
            presentation["variante_profil"] = f"Adaptez chaque étape au profil {profil.nom} : {profil.calibrage}."

    module_id = seance["module_id"]
    contenu = {
        "niveau": niveau,
        "trame": {"id": trame.id, "nom": trame.nom, "usage": trame.usage, "exemple": exemple, **presentation},
        "profil": {"id": profil.id, "nom": profil.nom,
                   "leviers": list(profil.leviers) + [CONSIGNE_PROFIL.get(profil.id, "")]},
        "vakog": {"canaux": [{"id": c.id, "nom": c.nom, "mots": list(c.mots[:2])} for c in ref.vakog],
                  "equilibre": EQUILIBRE_VAKOG},
        "lexique": {"substitutions": [{"interdit": s.interdit, "recommande": list(s.recommande)}
                                      for s in ref.substitutions],
                    "regle_negation": REGLE_NEGATION},
        "pression": {"id": seance["pression"], "libelle": PRESSION_LIBELLES[seance["pression"]],
                     "tactiques": [TACTIQUE_LIBELLES[t] for t in TACTIQUES_PAR_PRESSION[seance["pression"]]
                                   if t != TACTIQUE_NEUTRE]},
        "brief": {"duree_s": DUREE_BRIEF_S, "amp": PROTOCOLE_AMP},
    }
    if module_id in RATIO_CIBLE:
        contenu["ratio_ecoute"] = ("Écoute 70 % / parole 30 %." if module_id == "m3"
                                   else "Écoute 80–85 % / parole 15–20 %.")
    if module_id == "m6":
        contenu["negociation"] = NEGOCIATION
    return contenu
