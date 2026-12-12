"""Phase 1 — onboarding adaptatif (CDC §3, EF-10…13, CA-8). Logique pure.

`question_suivante(reponses)` renvoie la prochaine question à poser (ou None si le
diagnostic est complet) ; `resoudre(reponses)` produit le `ProfilSeance`.
Réponses attendues : `{"q1": situation, "q2": profil|"inconnu", "q2bis": besoin|"passer",
"q3": pression, "q4": enjeu}`.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .parametres import PRESSION_LIBELLES, PRESSIONS
from .referentiel import Referentiel, charger_referentiel

ENJEU_MIN, ENJEU_MAX = 10, 280
INCONNU, PASSER = "inconnu", "passer"


@dataclass(frozen=True)
class Situation:
    id: str
    libelle: str
    module_id: str
    trame_id: str
    profil_id: str
    pression: str


# CDC table 3.2 (Q1 → module, trame, profil, pression suggérée).
SITUATIONS = (
    Situation("imprevu", "Répondre à une question imprévue / prise de parole impromptue", "m1", "bluf",
              "pragmatique", "exigeant"),
    Situation("erreur", "Réparer une erreur ou un retard devant quelqu'un", "m1", "aaa", "affectif", "exigeant"),
    Situation("pitch", "Me présenter / présenter mon offre en 30 s", "m2", "pitch", "pragmatique", "bienveillant"),
    Situation("dirigeant", "Premier rendez-vous avec un dirigeant / découverte client", "m3", "samba", "econome",
              "exigeant"),
    Situation("convaincre", "Convaincre sans forcer / faire adhérer à un changement", "m4", "psb", "securitaire",
              "exigeant"),
    Situation("limite", "Poser une limite / recadrer quelqu'un de tendu", "m5", "calm", "orgueilleux",
              "confrontation"),
    Situation("feedback", "Donner un feedback managérial délicat", "m5", "4i", "affectif", "exigeant"),
    Situation("negocier", "Négocier un prix ou résister à une attaque publique", "m6", "poe", "manipulateur",
              "confrontation"),
)
SITUATIONS_PAR_ID = {s.id: s for s in SITUATIONS}

# Profils les plus pertinents par module, proposés en tête de Q2 (après le profil par défaut).
PROFILS_PERTINENTS = {
    "m1": ("pragmatique", "affectif", "orgueilleux"),
    "m2": ("pragmatique", "exclusif", "econome"),
    "m3": ("econome", "orgueilleux", "pragmatique"),
    "m4": ("securitaire", "affectif", "paranoiaque"),
    "m5": ("orgueilleux", "affectif", "manipulateur"),
    "m6": ("manipulateur", "econome", "paranoiaque"),
}

# Q2bis : « Votre interlocuteur réclame surtout… » → profil.
BESOINS = (
    ("garanties", "des garanties", "securitaire"),
    ("chiffres", "des chiffres", "econome"),
    ("reconnaissance", "de la reconnaissance", "orgueilleux"),
    ("nouveaute", "de la nouveauté", "exclusif"),
    ("lien", "du lien", "affectif"),
    ("rapidite", "de la rapidité", "pragmatique"),
    ("preuves", "des preuves, il se méfie", "paranoiaque"),
    ("faille", "il cherche la faille", "manipulateur"),
)
PROFIL_PAR_BESOIN = {b: p for b, _, p in BESOINS}

PRESSION_DESCRIPTIONS = {
    "bienveillant": "Déstabilisation 1 tour sur 3 : questions ouvertes, précisions, effet miroir.",
    "exigeant": "1 tour sur 2 : + interruptions, silences, objection prix, preuves chiffrées.",
    "confrontation": "Chaque tour : + effet Columbo, ultimatum, faux dilemme, procès d'intention.",
}


class OnboardingError(ValueError):
    """Réponse d'onboarding invalide (→ HTTP 400)."""


@dataclass(frozen=True)
class ProfilSeance:
    situation_id: str
    module_id: str
    profil_id: str
    pression: str
    enjeu: str
    trame_id: str

    def as_dict(self) -> dict:
        return asdict(self)


def _situation(reponses: dict) -> Situation:
    try:
        return SITUATIONS_PAR_ID[reponses["q1"]]
    except KeyError:
        raise OnboardingError("Q1 : situation inconnue.") from None


def profils_ordonnes(module_id: str, defaut: str, ref: Referentiel | None = None) -> list[str]:
    ref = ref or charger_referentiel()
    tete = [defaut] + [p for p in PROFILS_PERTINENTS[module_id] if p != defaut]
    return tete + [p for p in ref.ids("profils") if p not in tete]


def valider(reponses: dict, ref: Referentiel | None = None) -> None:
    """Valide les réponses déjà données (dans l'ordre) ; lève `OnboardingError`."""
    ref = ref or charger_referentiel()
    if not isinstance(reponses, dict):
        raise OnboardingError("Les réponses doivent être un objet.")
    if "q1" in reponses:
        _situation(reponses)
    if "q2" in reponses and reponses["q2"] not in (*ref.ids("profils"), INCONNU):
        raise OnboardingError("Q2 : profil inconnu.")
    if "q2bis" in reponses and reponses["q2bis"] not in (*PROFIL_PAR_BESOIN, PASSER):
        raise OnboardingError("Q2bis : réponse inconnue.")
    if "q3" in reponses and reponses["q3"] not in PRESSIONS:
        raise OnboardingError("Q3 : pression inconnue.")
    if "q4" in reponses:
        enjeu = reponses["q4"]
        if not isinstance(enjeu, str) or not ENJEU_MIN <= len(enjeu.strip()) <= ENJEU_MAX:
            raise OnboardingError(f"Q4 : enjeu de {ENJEU_MIN} à {ENJEU_MAX} caractères.")


def question_suivante(reponses: dict, ref: Referentiel | None = None) -> dict | None:
    """Prochaine question adaptée aux réponses précédentes ; None si le diagnostic est complet."""
    ref = ref or charger_referentiel()
    valider(reponses, ref)
    if "q1" not in reponses:
        return {"id": "q1", "intitule": "Quelle situation voulez-vous maîtriser ?", "type": "choix",
                "options": [{"id": s.id, "libelle": s.libelle, "detail": ref.module(s.module_id).nom}
                            for s in SITUATIONS]}
    situation = _situation(reponses)
    if "q2" not in reponses:
        options = [{"id": p, "libelle": ref.profil(p).nom, "detail": ref.profil(p).calibrage,
                    "suggere": p == situation.profil_id}
                   for p in profils_ordonnes(situation.module_id, situation.profil_id, ref)]
        options.append({"id": INCONNU, "libelle": "Je ne sais pas", "detail": "Une question de plus pour le cerner."})
        return {"id": "q2", "intitule": "Qui aurez-vous en face ?", "type": "choix", "options": options}
    if reponses["q2"] == INCONNU and "q2bis" not in reponses:
        options = [{"id": b, "libelle": libelle, "detail": ref.profil(p).nom} for b, libelle, p in BESOINS]
        options.append({"id": PASSER, "libelle": "Passer",
                        "detail": f"Profil par défaut : {ref.profil(situation.profil_id).nom}"})
        return {"id": "q2bis", "intitule": "Votre interlocuteur réclame surtout…", "type": "choix",
                "options": options}
    if "q3" not in reponses:
        return {"id": "q3", "intitule": "Quel niveau de pression voulez-vous affronter ?", "type": "choix",
                "options": [{"id": p, "libelle": PRESSION_LIBELLES[p], "detail": PRESSION_DESCRIPTIONS[p],
                             "suggere": p == situation.pression} for p in PRESSIONS]}
    if "q4" not in reponses:
        return {"id": "q4", "intitule": "Quel est l'enjeu concret ?", "type": "texte",
                "aide": "Une phrase. Ex. « Obtenir un budget de 40 k€ du COMEX ».",
                "min": ENJEU_MIN, "max": ENJEU_MAX}
    return None


def nombre_questions(reponses: dict) -> int:
    return 5 if reponses.get("q2") == INCONNU else 4


def resoudre(reponses: dict, ref: Referentiel | None = None) -> ProfilSeance:
    """Réponses complètes → `ProfilSeance` ; valeurs absentes = défauts du module (EF-10, CA-8)."""
    ref = ref or charger_referentiel()
    valider(reponses, ref)
    situation = _situation(reponses)
    if "q4" not in reponses:
        raise OnboardingError("Q4 : enjeu requis.")
    q2 = reponses.get("q2")
    if q2 in ref.ids("profils"):
        profil = q2
    else:
        profil = PROFIL_PAR_BESOIN.get(reponses.get("q2bis"), situation.profil_id)
    return ProfilSeance(situation.id, situation.module_id, profil, reponses.get("q3") or situation.pression,
                        reponses["q4"].strip(), situation.trame_id)


def recapitulatif(profil: ProfilSeance, niveau: str, ref: Referentiel | None = None) -> dict:
    """EF-13 : module, profil (clé de calibrage), pression, enjeu, trame, niveau."""
    ref = ref or charger_referentiel()
    p = ref.profil(profil.profil_id)
    return {
        "module": {"id": profil.module_id, "nom": ref.module(profil.module_id).nom},
        "profil": {"id": p.id, "nom": p.nom, "calibrage": p.calibrage},
        "pression": {"id": profil.pression, "libelle": PRESSION_LIBELLES[profil.pression]},
        "enjeu": profil.enjeu,
        "trame": {"id": profil.trame_id, "nom": ref.trame(profil.trame_id).nom},
        "niveau": niveau,
    }
