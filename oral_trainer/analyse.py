"""Analyse lexicale des prises de parole (CDC §6.2) — logique pure, sans I/O.

Béquilles, substitutions lexicales et lexique VAKOG proviennent de `REFERENTIEL_PEDAGOGIQUE.md`
(via `referentiel.py`) ; seuls quelques marqueurs complémentaires (flexions, marqueurs de
résultat, d'excuse, de concession) sont définis ici.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .referentiel import Referentiel, charger_referentiel

# Flexions courantes des mots VAKOG du référentiel (radicaux sans accents, préfixes de mots).
VAKOG_FLEXIONS = {
    "v": ("voir", "vois", "voit", "voy", "vue", "vision", "visualis", "image", "clair", "eclair", "perspective",
          "tableau", "horizon"),
    "a": ("entend", "ecout", "resonn", "diapason", "tempo", "sonne", "harmoni"),
    "k": ("saisi", "touch", "pese", "peser", "solide", "concret", "tangible", "ancr", "pilier", "poids"),
    "og": ("sent", "sens", "flair", "digere", "gout", "savour", "saveur"),
}
MARQUEURS_RESULTAT = (
    "gain", "gagn", "resultat", "cout de l'inaction", "risque", "marge", "perte", "perd", "rentab", "roi",
    "tresorerie", "econom", "benefice", "chiffre d'affaires", "croissance", "retour sur investissement",
)
EXCUSES = ("desole", "desolee", "pardon", "excusez-moi", "excuse-moi", "je m'excuse")
AGRESSIFS = ("vous avez tort", "c'est faux", "taisez-vous", "n'importe quoi", "vous ne comprenez rien",
             "ecoutez-moi bien", "c'est ridicule")
PRECAUTIONS = ("alors", "donc", "euh", "bon", "je pense que", "en fait", "du coup", "je crois que")
OUVREURS_QUESTION = ("comment", "qu'est-ce", "dans quelle mesure", "quel", "quelle", "quels", "quelles",
                     "pourquoi", "en quoi", "qu'attendez", "que pensez")
CONCESSIONS = ("j'accepte", "d'accord pour", "on peut baisser", "je peux baisser", "nous pouvons baisser",
               "je baisse", "geste commercial", "on peut descendre", "je vous accorde", "je vous offre",
               "remise de", "rabais")

_NEGATION_NE = re.compile(r"\bn(?:e\s+|')(?:[\w-]+\s+){0,3}?(?:pas|jamais|plus|rien|personne|aucun|aucune)\b")
_PAS_DE = re.compile(r"\bpas d(?:e\b|')")
_MOT = re.compile(r"[\w'-]+")
_PHRASE = re.compile(r"[^.!?…\n]+[.!?…]*")


def sans_accents(texte: str) -> str:
    return unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()


def normaliser(texte: str) -> str:
    """Minuscules, apostrophes unifiées, accents retirés, espaces compactés."""
    texte = texte.replace("’", "'").replace("‘", "'").replace("`", "'").lower()
    return re.sub(r"\s+", " ", sans_accents(texte)).strip()


def mots(texte: str) -> list[str]:
    """Mots du texte (une élision « l'idée » compte pour un mot)."""
    return _MOT.findall(normaliser(texte))


def phrases(texte: str) -> list[str]:
    return [p.strip() for p in _PHRASE.findall(texte) if _MOT.search(p)]


def contient(texte_norm: str, expression: str) -> bool:
    """Présence d'une expression (déjà normalisée) en début de mot."""
    return re.search(r"(?<![\w])" + re.escape(expression), texte_norm) is not None


def compter(texte_norm: str, expression: str) -> int:
    """Occurrences exactes d'une expression avec frontières de mots."""
    return len(re.findall(r"(?<![\w'])" + re.escape(expression) + r"(?![\w])", texte_norm))


def compter_bequilles(texte: str, ref: Referentiel | None = None) -> dict[str, int]:
    ref = ref or charger_referentiel()
    norm = normaliser(texte)
    return {b: compter(norm, normaliser(b)) for b in ref.bequilles}


def negations(texte: str) -> list[str]:
    """Négations directes : « ne … pas/jamais/plus/rien », « n'… pas », « pas de »."""
    norm = normaliser(texte)
    trouvees, zones = [], []
    for m in _NEGATION_NE.finditer(norm):
        trouvees.append(m.group(0))
        zones.append(m.span())
    for m in _PAS_DE.finditer(norm):
        if not any(a <= m.start() < b for a, b in zones):
            trouvees.append(m.group(0))
    return trouvees


def mots_vakog(texte: str, ref: Referentiel | None = None) -> dict[str, list[str]]:
    """Mots sensoriels détectés par canal (lexique du référentiel + flexions)."""
    ref = ref or charger_referentiel()
    norm = normaliser(texte)
    resultat = {}
    for canal in ref.vakog:
        radicaux = {normaliser(m) for m in canal.mots} | set(VAKOG_FLEXIONS.get(canal.id, ()))
        trouves = sorted({m for m in mots(texte) for r in radicaux if " " not in r and m.startswith(r)}
                         | {r for r in radicaux if " " in r and contient(norm, r)})
        resultat[canal.id] = trouves
    return resultat


def mots_proscrits(texte: str, ref: Referentiel | None = None) -> list[str]:
    ref = ref or charger_referentiel()
    norm = normaliser(texte)
    return [s.interdit for s in ref.substitutions for _ in range(compter(norm, normaliser(s.interdit)))]


def a_marqueur_resultat(texte: str) -> bool:
    norm = normaliser(texte)
    return any(contient(norm, m) for m in MARQUEURS_RESULTAT)


def nb_excuses(texte: str) -> int:
    norm = normaliser(texte)
    return sum(compter(norm, e) for e in EXCUSES)


def marqueurs_agressifs(texte: str) -> list[str]:
    norm = normaliser(texte)
    return [a for a in AGRESSIFS if contient(norm, a)]


def est_question_ouverte(phrase: str) -> bool:
    norm = normaliser(phrase)
    debut = any(norm.startswith(o) for o in OUVREURS_QUESTION)
    return debut or (phrase.rstrip().endswith("?") and any(contient(norm, o) for o in OUVREURS_QUESTION))


def concessions_sans_contrepartie(texte: str) -> list[str]:
    """Phrases contenant une concession sans structure conditionnelle « si … alors »."""
    resultat = []
    for p in phrases(texte):
        norm = normaliser(p)
        if any(contient(norm, c) for c in CONCESSIONS):
            if not (re.search(r"\bsi\b|\bs'(?=il|ils)", norm) and contient(norm, "alors")):
                resultat.append(p)
    return resultat


def commence_par_precaution(phrase: str) -> bool:
    norm = normaliser(phrase)
    return any(re.match(re.escape(p) + r"(?![\w])", norm) for p in PRECAUTIONS)


@dataclass
class Analyse:
    """Mesures agrégées sur les tours d'un locuteur."""
    nb_mots: int = 0
    tics: dict[str, int] = field(default_factory=dict)
    nb_tics: int = 0
    tics_pour_100: float = 0.0
    negations: list[str] = field(default_factory=list)
    vakog: dict[str, list[str]] = field(default_factory=dict)
    debit_mpm: float | None = None

    def as_dict(self) -> dict:
        return {"nb_mots": self.nb_mots, "tics": self.tics, "nb_tics": self.nb_tics,
                "tics_pour_100": self.tics_pour_100, "negations": len(self.negations),
                "vakog": self.vakog, "debit_mpm": self.debit_mpm}


def analyser(textes: list[str], durees_ms: list[int | None] | None = None,
             ref: Referentiel | None = None) -> Analyse:
    ref = ref or charger_referentiel()
    texte = "\n".join(textes)
    n = len(mots(texte))
    tics = compter_bequilles(texte, ref)
    total_tics = sum(tics.values())
    debit = None
    if durees_ms:
        mesures = [(len(mots(t)), d) for t, d in zip(textes, durees_ms) if d]
        duree = sum(d for _, d in mesures)
        if duree > 0:
            debit = round(sum(m for m, _ in mesures) / (duree / 60000), 1)
    return Analyse(n, tics, total_tics, round(100 * total_tics / n, 1) if n else 0.0,
                   negations(texte), mots_vakog(texte, ref), debit)


def ratio_parole(tours: list[dict]) -> float | None:
    """Part (en %) des mots prononcés par l'apprenant ; None si un seul locuteur."""
    apprenant = sum(len(mots(t["texte"])) for t in tours if t["locuteur"] == "apprenant")
    autre = sum(len(mots(t["texte"])) for t in tours if t["locuteur"] != "apprenant")
    if not apprenant or not autre:
        return None
    return round(100 * apprenant / (apprenant + autre), 1)
