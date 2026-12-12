"""Phase 4 — moteur de débriefing : évaluation /20 + axes d'amélioration concrets (CDC §6.3, EF-40…45).

Chaîne : `scoring.noter` (note déterministe, EF-44) → `scoring.debrief` (verdict, priorité, tics, 3 reformulations
locales) → `axes_amelioration` (constats chiffrés, actions, exercice, indicateur de réussite par critère)
→ enrichissement qualitatif facultatif par un moteur distant, **validé** par `valider_distant` (schéma JSON strict,
verbatims vérifiés, lexique contrôlé) avec repli local item par item.

Le LLM ne touche jamais aux notes : tout champ numérique qu'il renverrait est ignoré.
"""
from __future__ import annotations

import json
import re

from . import analyse as an
from . import scoring
from .ancrage import CONSIGNES
from .engines.base import EngineError, SimContext, Turn
from .parametres import TACTIQUE_LIBELLES, TACTIQUE_NEUTRE
from .referentiel import CRITERE_IDS, Referentiel, charger_referentiel

MAX_AXES = 3
MAX_CHAMP = 400       # longueur max d'un champ texte accepté du moteur distant
MAX_COMMENTAIRE = 300

# Noms d'étapes quand le référentiel décrit la trame en une seule ligne.
ETAPES_NOMMEES = {
    "bluf": ("conclusion d'abord", "raison", "prochaine étape"),
    "pitch": ("mission et cible", "résultat (« pour que… »)", "contrainte levée (« sans… »)"),
}

# Riposte attendue face à chaque tactique adverse (référentiel : réflexes, défense, Columbo…).
RIPOSTES = {
    "ouverture": "posez votre message clé dès la première phrase",
    "question_ouverte": "répondez d'abord en une phrase, puis développez",
    "demande_precision": "donnez un chiffre ou un exemple concret (trame ADD)",
    "effet_miroir": "reformulez le mot clé repris, puis précisez votre intention",
    "interruption": "« Je termine mon point en dix secondes » puis concluez",
    "silence": "tenez le silence, puis relancez par une question ouverte",
    "objection_prix": "isolez l'objection (« Hormis le prix, tout vous convient ? ») puis revalorisez",
    "preuve_chiffree": "citez un chiffre vérifiable et sa source",
    "effet_columbo": "traitez la question de la dernière minute comme une négociation : « Si…, alors… »",
    "ultimatum": "nommez l'ultimatum et revenez à l'enjeu sous-jacent",
    "faux_dilemme": "refusez le cadre binaire et proposez une troisième option",
    "proces_intention": "désamorcez par les faits, sans vous justifier",
    "cadrage_accusatoire": "recadrez : « Regardons les faits » puis votre position",
}

INDICATEURS = {
    "clarte": "1re phrase ≤ 25 mots portant la conclusion, 100 % des étapes de la trame, aucune phrase > 35 mots.",
    "vocal": "≤ 1 béquille pour 100 mots, débit entre 120 et 160 mots/min.",
    "impact": "0 négation directe, ≥ 2 mots sensoriels VAKOG, 1 gain ou coût de l'inaction chiffré.",
    "ecoute": "Chaque tactique adverse traitée explicitement ; ratio de parole dans la cible ±10 pts.",
    "posture": "0 mot proscrit, 0 excuse superflue, 0 marqueur agressif.",
}


def _extrait(phrase: str, n: int = 12) -> str:
    m = phrase.strip().rstrip(".!?… ").split()
    return " ".join(m[:n]) + (" …" if len(m) > n else "")


def _phrases_apprenant(tours: list[dict]) -> list[str]:
    return [p for t in tours if t["locuteur"] == "apprenant" for p in an.phrases(t["texte"])]


def _noms_etapes(trame_id: str, ref: Referentiel) -> tuple[str, ...]:
    marqueurs = scoring.MARQUEURS_TRAME.get(trame_id, ())
    if trame_id in ETAPES_NOMMEES:
        return ETAPES_NOMMEES[trame_id]
    etapes = ref.trame(trame_id).etapes
    return etapes if len(etapes) == len(marqueurs) else tuple(f"étape {i + 1}" for i in range(len(marqueurs)))


def etapes_manquantes(texte: str, trame_id: str, ref: Referentiel | None = None) -> list[str]:
    """Étapes de la trame dont aucun marqueur n'a été détecté."""
    ref = ref or charger_referentiel()
    etapes = scoring.MARQUEURS_TRAME.get(trame_id)
    if not etapes:
        return []
    norm = an.normaliser(texte)

    def present(m: str) -> bool:
        return an.compter(norm, m.strip()) > 0 if m.endswith(" ") else an.contient(norm, m)

    noms = _noms_etapes(trame_id, ref)
    return [noms[i] for i, marqueurs in enumerate(etapes) if not any(present(m) for m in marqueurs)]


# --- Constats + actions par critère : liste de (constat, action) -----------------------------------
def _clarte(phrases, texte, tours, module_id, trame_id, ref, carte):
    out = []
    premiere = phrases[0]
    n = len(an.mots(premiere))
    if an.commence_par_precaution(premiere):
        out.append((f"Ouverture par une précaution : « {_extrait(premiere)} ».",
                    "Supprimez l'amorce : votre première phrase commence par « Je recommande… » ou « Ma position… »."))
    elif n > scoring.PREMIERE_PHRASE_MAX:
        out.append((f"Phrase d'ouverture de {n} mots : le message clé est noyé.",
                    f"Ramenez l'ouverture à {scoring.PREMIERE_PHRASE_MAX} mots maximum, conclusion en tête."))
    manquantes = etapes_manquantes(texte, trame_id, ref)
    if manquantes:
        out.append((f"Trame {ref.trame(trame_id).nom} incomplète : manque " + ", ".join(manquantes) + ".",
                    "Ajoutez une phrase dédiée à chaque étape manquante, dans l'ordre de la trame."))
    for p in [p for p in phrases if len(an.mots(p)) > scoring.PHRASE_LONGUE][:2]:
        out.append((f"Phrase de {len(an.mots(p))} mots : « {_extrait(p)} ».",
                    "Coupez-la en deux ou trois phrases de 15 à 20 mots, une idée par phrase."))
    return out


def _vocal(phrases, texte, tours, module_id, trame_id, ref, carte):
    out = []
    tics = {b: n for b, n in carte.tics.items() if n}
    if tics:
        detail = ", ".join(f"« {b} » ×{n}" for b, n in sorted(tics.items(), key=lambda x: -x[1]))
        out.append((f"{sum(tics.values())} béquille(s) ({carte.analyse.get('tics_pour_100', 0)} pour 100 mots) : "
                    f"{detail}.", "Remplacez chaque béquille par un silence plein de 2 à 3 secondes, regard posé."))
    debit = carte.analyse.get("debit_mpm")
    if debit is not None and debit > scoring.DEBIT_MAX:
        out.append((f"Débit de {debit} mots/min : trop rapide, l'auditeur décroche.",
                    "Marquez un temps après chaque chiffre clé ; visez 140 mots/min."))
    elif debit is not None and debit < scoring.DEBIT_MIN:
        out.append((f"Débit de {debit} mots/min : trop lent, l'énergie retombe.",
                    "Raccourcissez les phrases et accentuez les verbes d'action ; visez 130 mots/min."))
    return out


def _impact(phrases, texte, tours, module_id, trame_id, ref, carte):
    out = []
    for p in [p for p in phrases if an.negations(p)][:2]:
        out.append((f"Négation directe : « {_extrait(p)} ».",
                    "Dites ce que vous visez, pas ce que vous refusez : « Ce que je vise, c'est… »."))
    if not any(an.mots_vakog(texte, ref).values()):
        exemples = ", ".join(f"« {c.mots[0]} »" for c in ref.vakog[:3])
        out.append(("Aucun mot sensoriel : discours abstrait.",
                    f"Insérez au moins deux mots VAKOG calés sur le profil ({exemples}…)."))
    if not an.a_marqueur_resultat(texte):
        out.append(("Aucun gain ni coût de l'inaction exprimé.",
                    "Chiffrez le gain ou la perte évitée : « Vous gagnez six semaines », « Le coût de l'inaction : … »."))
    return out


def _ecoute(phrases, texte, tours, module_id, trame_id, ref, carte):
    out = []
    cible, ratio = scoring.RATIO_CIBLE.get(module_id), carte.ratio_parole
    if cible is not None and ratio is not None and abs(ratio - cible) > 10:
        sens = "Parlez moins : une question, puis silence" if ratio > cible else "Prenez davantage la parole"
        out.append((f"Temps de parole de {ratio} % pour une cible de {cible:g} %.", f"{sens} ; visez {cible:g} %."))
    if module_id == "m3" and not any(an.est_question_ouverte(p) for p in phrases):
        out.append(("Aucune question ouverte posée.",
                    "Posez au moins trois questions : « Comment… ? », « Qu'est-ce qui… ? », « Dans quelle mesure… ? »."))
    if module_id == "m6":
        for c in an.concessions_sans_contrepartie(texte)[:2]:
            out.append((f"Concession sans contrepartie : « {_extrait(c)} ».",
                        "Conditionnez toute concession : « Si vous …, alors je … »."))
    for tactique, reponse in scoring._tactiques_ignorees(tours)[:2]:
        libelle = TACTIQUE_LIBELLES.get(tactique, tactique).split(" (")[0].split(" :")[0]
        out.append((f"Tactique « {libelle} » laissée sans réponse (« {reponse.strip() or '…'} »).",
                    "Riposte attendue : " + RIPOSTES.get(tactique, "nommez la tactique puis recadrez") + "."))
    return out


def _posture(phrases, texte, tours, module_id, trame_id, ref, carte):
    out = []
    subs = {an.normaliser(s.interdit): s for s in ref.substitutions}
    for mot in an.mots_proscrits(texte, ref):
        s = subs.get(an.normaliser(mot))
        cible = f"« {s.recommande[0]} »" if s else "le lexique d'exigence"
        out.append((f"Mot proscrit : « {mot} ».", f"Remplacez « {mot} » par {cible}."))
    excuses = an.nb_excuses(texte)
    if excuses >= 2 and trame_id != "aaa":
        out.append((f"{excuses} excuses superflues : position de faiblesse.",
                    "Remplacez l'excuse par la gratitude : « Merci pour votre patience »."))
    agressifs = an.marqueurs_agressifs(texte)
    if agressifs:
        out.append((f"Marqueur agressif : « {agressifs[0]} ».",
                    "Passez par la trame CALM : « J'entends votre point ; regardons les faits »."))
    return out


ANALYSEURS = {"clarte": _clarte, "vocal": _vocal, "impact": _impact, "ecoute": _ecoute, "posture": _posture}


def axes_amelioration(carte: scoring.Scorecard, tours: list[dict], module_id: str, trame_id: str,
                      ref: Referentiel | None = None, max_axes: int = MAX_AXES) -> list[dict]:
    """Axes classés du critère le plus faible au plus fort (égalité : ordre de grille), notes < 4 seulement.

    Le premier axe correspond toujours à la priorité unique (`scoring.critere_le_plus_faible`, EF-43/50).
    """
    ref = ref or charger_referentiel()
    phrases = _phrases_apprenant(tours)
    texte = "\n".join(t["texte"] for t in tours if t["locuteur"] == "apprenant")
    trame_nom = ref.trame(trame_id).nom
    candidats = sorted((c for c in CRITERE_IDS if carte.notes[c] < 4),
                       key=lambda c: (carte.notes[c], CRITERE_IDS.index(c)))
    axes = []
    for rang, c in enumerate(candidats[:max_axes], 1):
        paires = ANALYSEURS[c](phrases, texte, tours, module_id, trame_id, ref, carte) if phrases else []
        if not paires:  # note < 4 sans défaut localisable (ex. réponse vide) : consigne générique
            paires = [(carte.justifications.get(c, {}).get("phrase", "Critère sous le niveau attendu."),
                       scoring.PRIORITES[c])]
        axes.append({
            "rang": rang, "critere": c, "nom": ref.critere(c).nom, "note": carte.notes[c],
            "gain_potentiel": 4 - carte.notes[c],
            "constats": [p[0] for p in paires], "actions": list(dict.fromkeys(p[1] for p in paires)),
            "exercice": CONSIGNES[c].format(trame=trame_nom), "indicateur": INDICATEURS[c],
        })
    return axes


def points_forts(carte: scoring.Scorecard, ref: Referentiel | None = None) -> list[dict]:
    """Critères à 4/4 (à préserver), avec leur justification."""
    ref = ref or charger_referentiel()
    return [{"critere": c, "nom": ref.critere(c).nom, "phrase": carte.justifications.get(c, {}).get("phrase", "")}
            for c in CRITERE_IDS if carte.notes[c] == 4]


# --- Validation de la sortie distante (EF-42) --------------------------------------------------
class DebriefInvalide(ValueError):
    """Sortie du moteur distant non conforme au schéma : on retombe sur le débrief local."""


_CONTROLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _texte(valeur, maxi: int, nom: str) -> str:
    if not isinstance(valeur, str):
        raise DebriefInvalide(f"{nom} : chaîne attendue")
    v = _CONTROLE.sub("", valeur).strip()
    if not v or len(v) > maxi:
        raise DebriefInvalide(f"{nom} : longueur hors bornes")
    return v


def extraire_json(texte: str) -> dict:
    """Tolère les clôtures ```json et un texte parasite autour de l'objet."""
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut < 0 or fin <= debut:
        raise DebriefInvalide("aucun objet JSON")
    try:
        obj = json.loads(texte[debut:fin + 1])
    except ValueError:
        raise DebriefInvalide("JSON illisible") from None
    if not isinstance(obj, dict):
        raise DebriefInvalide("objet JSON attendu")
    return obj


def _reformulation_conforme(item, texte_apprenant_norm: str, ref: Referentiel) -> dict:
    if not isinstance(item, dict):
        raise DebriefInvalide("reformulation : objet attendu")
    original = _texte(item.get("original"), MAX_CHAMP, "original")
    reformulation = _texte(item.get("reformulation"), MAX_CHAMP, "reformulation")
    regle = _texte(item.get("regle"), MAX_CHAMP, "regle")
    if an.normaliser(original).strip(" .!?…«»\"") not in texte_apprenant_norm:
        raise DebriefInvalide("verbatim non cité mot pour mot")
    if sum(an.compter_bequilles(reformulation, ref).values()) or an.mots_proscrits(reformulation, ref):
        raise DebriefInvalide("reformulation hors lexique du référentiel")
    if an.negations(reformulation):
        raise DebriefInvalide("négation directe dans la reformulation")
    return {"original": original, "reformulation": reformulation, "regle": regle}


def valider_distant(texte: str, tours: list[dict], reformulations_locales: list[dict],
                    ref: Referentiel | None = None) -> dict:
    """Schéma : {synthese?: str, reformulations: [3 × {original, reformulation, regle}], commentaires?: {critère: str}}.

    Structure invalide → `DebriefInvalide` (repli local complet). Item invalide → remplacé par l'item local de même
    rang (repli partiel), compté dans `rejets`. Toute autre clé (notes, total…) est ignorée (EF-44).
    """
    ref = ref or charger_referentiel()
    obj = extraire_json(texte)
    items = obj.get("reformulations")
    if not isinstance(items, list) or len(items) != 3:
        raise DebriefInvalide("exactement 3 reformulations attendues")
    norm = an.normaliser("\n".join(t["texte"] for t in tours if t["locuteur"] == "apprenant"))
    retenues, rejets = [], 0
    for i, item in enumerate(items):
        try:
            retenues.append({**_reformulation_conforme(item, norm, ref), "source": "distant"})
        except DebriefInvalide:
            rejets += 1
            retenues.append({**reformulations_locales[i], "source": "local"})
    if rejets == 3:
        raise DebriefInvalide("aucune reformulation conforme")
    resultat = {"reformulations": retenues, "rejets": rejets}
    if obj.get("synthese") is not None:
        try:
            resultat["synthese"] = _texte(obj["synthese"], MAX_CHAMP, "synthese")
        except DebriefInvalide:
            pass
    commentaires = obj.get("commentaires")
    if isinstance(commentaires, dict):
        propres = {}
        for c in CRITERE_IDS:
            try:
                propres[c] = _texte(commentaires.get(c), MAX_COMMENTAIRE, c)
            except DebriefInvalide:
                continue
        if propres:
            resultat["commentaires"] = propres
    return resultat


# --- Orchestration ------------------------------------------------------------------------------
def resume_pour_moteur(carte: scoring.Scorecard, axes: list[dict], trame_id: str, ref: Referentiel) -> dict:
    priorite = scoring.critere_le_plus_faible(carte.notes)
    return {"total": carte.total, "notes": dict(carte.notes), "trame": ref.trame(trame_id).nom,
            "priorite": ref.critere(priorite).nom,
            "defauts": [constat for axe in axes for constat in axe["constats"]][:8]}


def construire_debrief(seance: dict, tours: list[dict], ref: Referentiel | None = None,
                       moteur=None) -> tuple[scoring.Scorecard, dict]:
    """Évalue une séance et renvoie (carte de score, débrief complet persistable en JSON).

    `seance` : dict avec `id`, `module_id`, `profil_id`, `pression`, `enjeu`, `trame_id`, `niveau`?.
    `moteur` : moteur de la session ; seul un moteur doté de `debrief()` (distant) enrichit le qualitatif.
    """
    ref = ref or charger_referentiel()
    module_id, trame_id, enjeu = seance["module_id"], seance["trame_id"], seance["enjeu"]
    carte = scoring.noter(tours, module_id, trame_id, ref)  # EF-44 : seule source de la note
    debrief = scoring.debrief(carte, tours, trame_id, enjeu, ref)
    axes = axes_amelioration(carte, tours, module_id, trame_id, ref)
    debrief.update(justifications=carte.justifications, analyse=carte.analyse, ratio_parole=carte.ratio_parole,
                   axes=axes, points_forts=points_forts(carte, ref),
                   bareme={"total": 20, "par_critere": 4})
    if moteur is None or not callable(getattr(moteur, "debrief", None)):
        return carte, debrief
    contexte = SimContext(seance["id"], module_id, seance["profil_id"], seance["pression"], enjeu, trame_id,
                          seance.get("niveau") or "shu")
    historique = [Turn(t["locuteur"], t["texte"], t.get("tactique")) for t in tours]
    try:
        brut = moteur.debrief(contexte, historique, resume_pour_moteur(carte, axes, trame_id, ref))
        distant = valider_distant(brut, tours, debrief["reformulations"], ref)
    except EngineError as e:
        debrief["repli"] = f"{e.message} Débrief qualitatif local utilisé."
        return carte, debrief
    except DebriefInvalide:
        debrief["repli"] = "Réponse du moteur distant non conforme : débrief qualitatif local utilisé."
        return carte, debrief
    debrief["reformulations"] = distant["reformulations"]
    for cle in ("synthese", "commentaires"):
        if cle in distant:
            debrief[cle] = distant[cle]
    debrief["source"] = getattr(moteur, "name", "distant")
    if distant["rejets"]:
        debrief["repli"] = f"{distant['rejets']} reformulation(s) distante(s) rejetée(s) et remplacée(s) localement."
    return carte, debrief
