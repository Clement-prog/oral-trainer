"""Phase 4 — notation déterministe /20 (CDC §6.1–6.3, EF-40…44) et débrief local.

La note est **toujours** calculée ici, quel que soit le moteur IA (EF-44).
Entrée : tours de la séance (`{"locuteur", "texte", "duree_ms"?, "tactique"?}`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import analyse as an
from .parametres import TACTIQUE_NEUTRE
from .referentiel import CRITERE_IDS, Referentiel, charger_referentiel

# Marqueurs d'étapes par trame : une étape est détectée si l'un de ses marqueurs apparaît (CDC §6.2 Clarté).
MARQUEURS_TRAME: dict[str, tuple[tuple[str, ...], ...]] = {
    "bluf": (("je recommande", "je propose", "je vous propose", "ma recommandation", "l'essentiel", "ma position",
              "decision", "objectif", "en un mot", "conclusion", "notre priorite"),
             ("parce que", "car ", "grace a", "en effet", "concretement", "la raison"),
             ("prochaine etape", "des ", "d'ici", "maintenant", "decidons", "validons", "je vous invite")),
    "what_so_what": (("aujourd'hui", "constat", "situation", "le fait"),
                     ("consequence", "cela signifie", "impact", "enjeu", "donc"),
                     ("prochaine etape", "maintenant", "je propose", "decidons", "je vous invite")),
    "psb": (("probleme", "difficulte", "friction", "risque", "cout"),
            ("solution", "je propose", "nous proposons", "dispositif", "je recommande"),
            ("benefice", "gain", "resultat", "vous gagnez", "permet")),
    "add": (("oui", "la reponse", "precisement", "exactement", "ma reponse"),
            ("concretement", "par exemple", "en detail", "chiffre"),
            ("valeur", "benefice", "gain", "pour vous")),
    "calm": (("si je comprends", "clarifier", "precisement", "vous voulez dire", "si je vous entends"),
             ("j'entends", "je comprends", "je note", "legitime"),
             ("je propose", "je vous propose", "voici", "prochaine etape"),
             ("coherent", "coherence", "ensemble", "notre objectif", "engagement")),
    "4i": (("j'ai constate", "j'ai observe", "constat", "le fait"),
           ("impact", "consequence", "effet"),
           ("je t'invite", "je vous invite", "qu'en penses-tu", "qu'en pensez-vous", "comment"),
           ("engag", "implication", "ensemble", "prochaine etape", "d'ici")),
    "aaa": (("je reconnais", "c'est vrai", "effectivement", "j'ai fait", "erreur"),
            ("merci", "j'apprecie", "je mesure", "votre patience"),
            ("je vais", "je m'engage", "des ", "voici ce que", "correctif")),
    "poe": (("position", "nous proposons", "notre offre"),
            ("objectif", "nous visons"),
            ("enjeu", "ce qui compte", "l'essentiel", "sous-jacent")),
    "pitch": (("ma mission", "j'aide", "nous aidons", "aider"),
              ("pour qu", "afin"),
              ("sans ",)),
    "samba": (("situation", "aujourd'hui", "contexte"),
              ("qui decide", "decideur", "acheteur", "decision"),
              ("motivation", "pourquoi", "ce qui vous", "priorite"),
              ("budget", "investissement", "enveloppe", "cout"),
              ("agenda", "quand", "calendrier", "echeance", "delai")),
}
# Ratio de parole apprenant cible (en %) par module [Réf. II.1].
RATIO_CIBLE = {"m3": 30.0, "m6": 17.5}
DEBIT_MIN, DEBIT_MAX = 110, 170
PHRASE_LONGUE, PREMIERE_PHRASE_MAX = 35, 25


def borne(note: int) -> int:
    return max(0, min(4, note))


@dataclass
class Scorecard:
    notes: dict[str, int]
    justifications: dict[str, dict]
    analyse: dict
    tics: dict[str, int]
    ratio_parole: float | None = None
    details: dict = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.notes[c] for c in CRITERE_IDS)

    def as_dict(self) -> dict:
        return {"notes": dict(self.notes), "total": self.total, "justifications": self.justifications,
                "analyse": self.analyse, "tics": self.tics, "ratio_parole": self.ratio_parole,
                "details": self.details}


def taux_trame(texte: str, trame_id: str) -> float:
    etapes = MARQUEURS_TRAME.get(trame_id)
    if not etapes:
        return 1.0
    norm = an.normaliser(texte)

    def present(m: str) -> bool:  # un espace final impose le mot exact (« car », « des », « sans »)
        return an.compter(norm, m.strip()) > 0 if m.endswith(" ") else an.contient(norm, m)

    return sum(1 for marqueurs in etapes if any(present(m) for m in marqueurs)) / len(etapes)


def note_vocal_bareme(tics_pour_100: float) -> int:
    for seuil, note in ((1, 4), (3, 3), (5, 2), (8, 1)):
        if tics_pour_100 <= seuil:
            return note
    return 0


def _premiere(liste, predicat, defaut=""):
    return next((x for x in liste if predicat(x)), defaut)


def noter(tours: list[dict], module_id: str, trame_id: str, ref: Referentiel | None = None) -> Scorecard:
    """Applique les heuristiques CDC §6.2 aux seuls tours `apprenant`."""
    ref = ref or charger_referentiel()
    tours_app = [t for t in tours if t["locuteur"] == "apprenant" and t["texte"].strip()]
    textes = [t["texte"] for t in tours_app]
    texte = "\n".join(textes)
    phrases = [p for t in textes for p in an.phrases(t)]
    mesure = an.analyser(textes, [t.get("duree_ms") for t in tours_app], ref)
    ratio = an.ratio_parole(tours)
    notes, just, details = {}, {}, {}

    if not phrases:  # réponse vide : 0 partout (descripteurs « 0 »)
        for c in CRITERE_IDS:
            notes[c] = 0
            just[c] = {"phrase": "Aucune prise de parole exploitable.", "verbatim": ""}
        return Scorecard(notes, just, mesure.as_dict(), mesure.tics, ratio, details)

    # --- Clarté et architecture --------------------------------------------------------------
    premiere = phrases[0]
    n_premiere = len(an.mots(premiere))
    clarte, raisons = 4, []
    if n_premiere > PREMIERE_PHRASE_MAX or an.commence_par_precaution(premiere):
        clarte -= 1
        raisons.append("message clé noyé en ouverture" if n_premiere > PREMIERE_PHRASE_MAX
                       else "ouverture par une précaution au lieu du message clé")
    taux = taux_trame(texte, trame_id)
    details["taux_trame"] = round(taux, 2)
    if taux < 0.5:
        clarte -= 1
        raisons.append(f"trame {ref.trame(trame_id).nom} peu reconnaissable ({round(taux * 100)} % des étapes)")
    longues = [p for p in phrases if len(an.mots(p)) > PHRASE_LONGUE]
    if longues:
        clarte -= min(2, len(longues))
        raisons.append(f"{len(longues)} phrase(s) de plus de {PHRASE_LONGUE} mots")
    notes["clarte"] = borne(clarte)
    just["clarte"] = {"phrase": ("Message clé en amorce, trame lisible." if not raisons
                                 else "À corriger : " + " ; ".join(raisons) + "."),
                      "verbatim": longues[0] if longues else premiere}

    # --- Maîtrise vocale et tempo ------------------------------------------------------------
    vocal = note_vocal_bareme(mesure.tics_pour_100)
    raisons = [f"{mesure.nb_tics} béquille(s), soit {mesure.tics_pour_100} pour 100 mots"]
    if mesure.debit_mpm is not None and not DEBIT_MIN <= mesure.debit_mpm <= DEBIT_MAX:
        vocal -= 1
        raisons.append(f"débit de {mesure.debit_mpm} mots/min hors de la plage {DEBIT_MIN}–{DEBIT_MAX}")
    notes["vocal"] = borne(vocal)
    pire = max(phrases, key=lambda p: sum(an.compter_bequilles(p, ref).values()))
    just["vocal"] = {"phrase": " ; ".join(raisons).capitalize() + ".", "verbatim": pire}

    # --- Impact psychologique et cadrage --------------------------------------------------
    impact, raisons = 4, []
    n_neg = len(mesure.negations)
    if n_neg >= 2:
        impact -= n_neg // 2
    if n_neg:
        raisons.append(f"{n_neg} négation(s) directe(s)")
    nb_vakog = sum(len(v) for v in mesure.vakog.values())
    if not nb_vakog:
        impact -= 1
        raisons.append("aucun mot sensoriel VAKOG")
    if not an.a_marqueur_resultat(texte):
        impact -= 1
        raisons.append("aucune orientation résultat ou perte évitée")
    notes["impact"] = borne(impact)
    verb = _premiere(phrases, lambda p: an.negations(p)) or _premiere(
        phrases, lambda p: any(an.mots_vakog(p, ref).values()), premiere)
    just["impact"] = {"phrase": ("Langage positif, sensoriel et orienté résultat." if not raisons
                                 else "À corriger : " + " ; ".join(raisons) + "."), "verbatim": verb}

    # --- Écoute et réactivité tactique -----------------------------------------------------
    ecoute, raisons, verb = 4, [], premiere
    cible = RATIO_CIBLE.get(module_id)
    if cible is not None and ratio is not None and abs(ratio - cible) > 10:
        ecoute -= 1
        raisons.append(f"temps de parole de {ratio} % pour une cible de {cible:g} %")
    if module_id == "m3" and not any(an.est_question_ouverte(p) for p in phrases):
        ecoute -= 1
        raisons.append("aucune question ouverte (Comment, Qu'est-ce qui, Dans quelle mesure)")
    if module_id == "m6":
        concessions = an.concessions_sans_contrepartie(texte)
        if concessions:
            ecoute -= 2 * len(concessions)
            raisons.append(f"{len(concessions)} concession(s) sans « si… alors »")
            verb = concessions[0]
    ignorees = _tactiques_ignorees(tours)
    if ignorees:
        ecoute -= 1
        raisons.append(f"tactique adverse sans réponse explicite ({ignorees[0][0]})")
        verb = ignorees[0][1] or verb
    notes["ecoute"] = borne(ecoute)
    just["ecoute"] = {"phrase": ("Rebonds immédiats, pièges traités." if not raisons
                                 else "À corriger : " + " ; ".join(raisons) + "."), "verbatim": verb}

    # --- Alignement et posture ---------------------------------------------------------------
    posture, raisons = 4, []
    proscrits = an.mots_proscrits(texte, ref)
    if proscrits:
        posture -= len(proscrits)
        raisons.append("mot(s) proscrit(s) : " + ", ".join(f"« {p} »" for p in proscrits))
    excuses = an.nb_excuses(texte)
    if excuses >= 2 and trame_id != "aaa":
        posture -= 1
        raisons.append(f"{excuses} excuses superflues")
    agressifs = an.marqueurs_agressifs(texte)
    if agressifs:
        posture -= 1
        raisons.append("marqueur agressif (« " + agressifs[0] + " »)")
    notes["posture"] = borne(posture)
    verb = _premiere(phrases, lambda p: an.mots_proscrits(p, ref) or an.nb_excuses(p)
                     or an.marqueurs_agressifs(p), premiere)
    just["posture"] = {"phrase": ("Posture assertive et congruente." if not raisons
                                  else "À corriger : " + " ; ".join(raisons) + "."), "verbatim": verb}

    return Scorecard(notes, just, mesure.as_dict(), mesure.tics, ratio, details)


def _tactiques_ignorees(tours: list[dict]) -> list[tuple[str, str]]:
    """Tactiques de déstabilisation suivies d'une réponse de moins de 4 mots."""
    ignorees = []
    for i, t in enumerate(tours):
        if t["locuteur"] != "interlocuteur" or not t.get("tactique") or t["tactique"] == TACTIQUE_NEUTRE:
            continue
        suivant = next((s for s in tours[i + 1:] if s["locuteur"] == "apprenant"), None)
        if suivant is not None and len(an.mots(suivant["texte"])) < 4:
            ignorees.append((t["tactique"], suivant["texte"]))
    return ignorees


def critere_le_plus_faible(notes: dict[str, int]) -> str:
    """EF-50 : note la plus basse, égalité départagée dans l'ordre de la grille."""
    return min(CRITERE_IDS, key=lambda c: (notes[c], CRITERE_IDS.index(c)))


# --- Débrief local (EF-41…43) -----------------------------------------------------------------
MODELES_TRAME = {
    "bluf": "Ma recommandation : {enjeu}. La raison tient en un chiffre clé. Prochaine étape : validons-la aujourd'hui.",
    "what_so_what": "Voici le constat : {enjeu}. Concrètement, cela signifie un gain visible. "
                    "Maintenant, je vous propose une décision claire.",
    "psb": "Le problème : le coût de l'inaction. La solution : {enjeu}. Le bénéfice : un résultat solide et mesurable.",
    "add": "Oui. Concrètement : {enjeu}. Pour vous, la valeur est un gain clair dès ce trimestre.",
    "calm": "Si je vous entends bien, l'essentiel est {enjeu}. J'entends votre exigence. "
            "Je vous propose un cadre précis, cohérent avec notre objectif commun.",
    "4i": "J'ai constaté un écart sur {enjeu}. L'impact est concret pour l'équipe. "
          "Qu'en penses-tu ? Engageons-nous ensemble sur une prochaine étape datée.",
    "aaa": "Je reconnais ce retard. Merci pour votre patience. Voici ce que je fais dès aujourd'hui : {enjeu}.",
    "poe": "Notre position est ferme ; notre objectif est clair : {enjeu}. "
           "Si vous acceptez ce cadre, alors nous pourrons envisager la suite.",
    "pitch": "Ma mission est d'aider mes clients à réussir {enjeu}, pour qu'ils voient clair dans leur horizon, "
             "sans perdre de temps.",
    "samba": "Comment se présente aujourd'hui la situation sur {enjeu} ? Qui tranchera, et sur quel calendrier ?",
}


def nettoyer(phrase: str, ref: Referentiel | None = None) -> str:
    """Retire béquilles et précautions d'ouverture, applique les substitutions lexicales."""
    ref = ref or charger_referentiel()
    texte = phrase
    for b in sorted(ref.bequilles, key=len, reverse=True):
        texte = re.sub(r"(?i)(?<![\w'])" + re.escape(b) + r"(?![\w])[\s,]*", "", texte)
    for s in ref.substitutions:
        texte = re.sub(r"(?i)" + re.escape(s.interdit), s.recommande[0], texte)
    texte = re.sub(r"(?i)^\s*(alors|donc|bon|je pense que|je crois que)\b[\s,]*", "", texte)
    texte = re.sub(r"\s+([,.?!…])", r"\1", re.sub(r"\s{2,}", " ", texte)).strip(" ,")
    return (texte[:1].upper() + texte[1:]) if texte else texte


def _defauts(phrase: str, ref: Referentiel) -> list[str]:
    regles = []
    if sum(an.compter_bequilles(phrase, ref).values()):
        regles.append("purge des béquilles verbales")
    if an.commence_par_precaution(phrase):
        regles.append("BLUF : message clé dès la première phrase")
    if an.mots_proscrits(phrase, ref):
        regles.append("substitutions lexicales")
    if an.negations(phrase):
        regles.append("zéro négation directe : dites ce qui est visé")
    if len(an.mots(phrase)) > PHRASE_LONGUE:
        regles.append("phrases courtes")
    return regles


def enjeu_inline(enjeu: str) -> str:
    """« Obtenir un budget. » → « obtenir un budget » (sigles conservés)."""
    e = enjeu.strip().rstrip(".!… ")
    return e if len(e) > 1 and e[1].isupper() else e[:1].lower() + e[1:]


def reformulations(tours: list[dict], trame_id: str, enjeu: str, ref: Referentiel | None = None) -> list[dict]:
    """3 reformulations d'élite : verbatims les plus fautifs → version nettoyée (gabarits locaux)."""
    ref = ref or charger_referentiel()
    phrases = [p for t in tours if t["locuteur"] == "apprenant" for p in an.phrases(t["texte"])]
    classees = sorted(((len(_defauts(p, ref)), -i, p) for i, p in enumerate(phrases)), reverse=True)
    resultat = []
    for nb, _, p in classees:
        if nb == 0 or len(resultat) == 3:
            break
        propre = nettoyer(p, ref)
        if an.negations(propre):  # on retire les segments négatifs ; on affirme l'objectif à la place
            segments = [s for s in re.split(r"\s*[,;]\s*", propre.rstrip(".!?… ")) if s and not an.negations(s)]
            affirme = f"Ce que je vise : {enjeu_inline(enjeu)}."
            propre = (", ".join(segments) + ". " + affirme) if segments else affirme
            propre = propre[:1].upper() + propre[1:]
        resultat.append({"original": p, "reformulation": propre, "regle": ", ".join(_defauts(p, ref))})
    modele = MODELES_TRAME.get(trame_id, MODELES_TRAME["bluf"]).format(enjeu=enjeu_inline(enjeu))
    reste = [p for _, _, p in classees if p not in {r["original"] for r in resultat}]
    while len(resultat) < 3:
        original = reste.pop(0) if reste else ""
        resultat.append({"original": original, "reformulation": modele,
                         "regle": f"trame {ref.trame(trame_id).nom} appliquée à l'enjeu"})
    return resultat


PRIORITES = {
    "clarte": "Ouvrez par votre conclusion (BLUF) et déroulez la trame sans digression.",
    "vocal": "Remplacez chaque béquille par un silence plein de 3 secondes.",
    "impact": "Bannissez la négation directe et parlez gain ou coût de l'inaction, en images.",
    "ecoute": "Traitez chaque tactique adverse avant d'avancer ; zéro concession sans « si… alors ».",
    "posture": "Tenez un « je » assertif : zéro excuse superflue, lexique d'exigence.",
}


def debrief(scorecard: Scorecard, tours: list[dict], trame_id: str, enjeu: str,
            ref: Referentiel | None = None) -> dict:
    ref = ref or charger_referentiel()
    priorite = critere_le_plus_faible(scorecard.notes)
    total = scorecard.total
    verdict = ("Niveau d'élite : verrouillez-le sous pression." if total >= 17 else
               "Solide, mais perfectible." if total >= 14 else
               "Insuffisant pour un enjeu réel." if total >= 10 else
               "Non opérationnel en l'état : reprenez la trame pas à pas.")
    textes_app = [t["texte"] for t in tours if t["locuteur"] == "apprenant"]
    verbatims_tics = [p for t in textes_app for p in an.phrases(t) if sum(an.compter_bequilles(p, ref).values())]
    return {
        "verdict": f"{total}/20. {verdict}",
        "priorite": {"critere": priorite, "nom": ref.critere(priorite).nom, "consigne": PRIORITES[priorite]},
        "verbatims_tics": verbatims_tics[:5],
        "reformulations": reformulations(tours, trame_id, enjeu, ref),
        "source": "local",
    }
