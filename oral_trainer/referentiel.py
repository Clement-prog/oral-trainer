"""Parseur de `REFERENTIEL_PEDAGOGIQUE.md` → catalogue typé immuable (P3).

Le référentiel reste la seule source de vérité : si sa forme change (nombre de
modules, profils, critères…), `ReferentielError` est levée explicitement.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from .config import REFERENTIEL_PATH

CRITERE_IDS = ("clarte", "vocal", "impact", "ecoute", "posture")
VAKOG_IDS = {"Visuel": "v", "Auditif": "a", "Kinesthésique": "k", "Olfactif/Gustatif": "og"}
_TRAMES_REFLEXES = (  # (mot-clé dans le nom, identifiant stable)
    ("What", "what_so_what"), ("Problème", "psb"), ("ADD", "add"),
    ("CALM", "calm"), ("4 I", "4i"), ("AAA", "aaa"),
)


class ReferentielError(ValueError):
    """Le référentiel ne correspond plus à la forme attendue."""


def slugify(texte: str) -> str:
    sans_accent = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", sans_accent.lower()).strip("_")


@dataclass(frozen=True)
class Module:
    id: str
    numero: int
    nom: str
    description: str


@dataclass(frozen=True)
class Profil:
    id: str
    nom: str
    leviers: tuple[str, ...]

    @property
    def calibrage(self) -> str:
        return ", ".join(self.leviers)


@dataclass(frozen=True)
class Critere:
    id: str
    nom: str
    description: str
    bareme: int = 4


@dataclass(frozen=True)
class Trame:
    id: str
    nom: str
    etapes: tuple[str, ...]
    usage: str


@dataclass(frozen=True)
class Substitution:
    interdit: str
    recommande: tuple[str, ...]


@dataclass(frozen=True)
class Canal:
    id: str
    nom: str
    mots: tuple[str, ...]


@dataclass(frozen=True)
class Niveau:
    id: str
    nom: str
    devise: str
    description: str


@dataclass(frozen=True)
class Referentiel:
    modules: tuple[Module, ...]
    profils: tuple[Profil, ...]
    criteres: tuple[Critere, ...]
    trames: tuple[Trame, ...]
    bequilles: tuple[str, ...]
    substitutions: tuple[Substitution, ...]
    vakog: tuple[Canal, ...]
    niveaux: tuple[Niveau, ...]

    def _chercher(self, collection, ident: str):
        for element in collection:
            if element.id == ident:
                return element
        raise KeyError(ident)

    def module(self, ident: str) -> Module:
        return self._chercher(self.modules, ident)

    def profil(self, ident: str) -> Profil:
        return self._chercher(self.profils, ident)

    def critere(self, ident: str) -> Critere:
        return self._chercher(self.criteres, ident)

    def trame(self, ident: str) -> Trame:
        return self._chercher(self.trames, ident)

    def ids(self, collection: str) -> tuple[str, ...]:
        return tuple(e.id for e in getattr(self, collection))

    def as_dict(self) -> dict:
        d = asdict(self)
        for profil, brut in zip(self.profils, d["profils"]):
            brut["calibrage"] = profil.calibrage
        return d


def _ligne(texte: str, marqueur: str) -> str:
    for ligne in texte.splitlines():
        if marqueur in ligne:
            return ligne
    raise ReferentielError(f"Marqueur introuvable : {marqueur!r}")


def _verifier(nom: str, elements, attendu: int):
    if len(elements) != attendu:
        raise ReferentielError(f"{nom} : {len(elements)} trouvés, {attendu} attendus")


def _etapes(nom: str) -> tuple[str, str]:
    """Sépare « ADD (Answer – Detail – …) » en (« ADD », étapes)."""
    m = re.fullmatch(r"(.+?) \((.+)\)", nom)
    if m:
        return m.group(1).strip(), tuple(e.strip() for e in m.group(2).split("–"))
    if "?" in nom:
        return nom, tuple(p.strip() + " ?" for p in nom.split("?") if p.strip())
    return nom, tuple(e.strip() for e in nom.split("–"))


def parser(texte: str) -> Referentiel:
    modules = tuple(
        Module(f"m{n}", int(n), nom.strip(), desc.strip())
        for n, nom, desc in re.findall(r"^\s*- \*Module (\d) — (.+?)\* \((.+)\)\.?\s*$", texte, re.M)
    )
    _verifier("modules", modules, 6)
    if [m.numero for m in modules] != [1, 2, 3, 4, 5, 6]:
        raise ReferentielError("modules non numérotés de 1 à 6")

    profils = tuple(
        Profil(slugify(nom.split("/")[0]), nom, tuple(l.strip() for l in leviers.split(",")))
        for nom, leviers in re.findall(r"\*([^*]+)\* \(([^)]+)\)", _ligne(texte, "Calibrer selon le profil"))
    )
    _verifier("profils", profils, 8)

    criteres_bruts = re.findall(r"^\s*- \*(.+?) \(/4\)\* : (.+?)\s*$", texte, re.M)
    _verifier("critères", criteres_bruts, 5)
    criteres = tuple(Critere(i, nom, desc) for i, (nom, desc) in zip(CRITERE_IDS, criteres_bruts))

    bequilles = tuple(re.findall(r"« (.+?) »", _ligne(texte, "Purge des béquilles")))
    _verifier("béquilles", bequilles, 3)

    substitutions = tuple(
        Substitution(interdit, tuple(r.strip() for r in reco.split("/")))
        for interdit, reco in re.findall(
            r"bannir \*« (.+?) »\* → \*« (.+?) »\*", _ligne(texte, "Substitutions lexicales")
        )
    )
    _verifier("substitutions", substitutions, 3)

    vakog = tuple(
        Canal(VAKOG_IDS[nom], nom, tuple(m.strip() for m in mots.split(",")))
        for nom, mots in re.findall(
            r"(Visuel|Auditif|Kinesthésique|Olfactif/Gustatif) \(\*(.+?)\*\)", _ligne(texte, "VAKOG :")
        )
    )
    _verifier("canaux VAKOG", vakog, 4)

    niveaux = tuple(
        Niveau(nom.lower(), nom, devise, desc.strip())
        for nom, devise, desc in re.findall(r"^\s*- \*(Shu|Ha|Ri)\* \((.+?)\) : (.+?)\s*$", texte, re.M)
    )
    _verifier("niveaux Shu-Ha-Ri", niveaux, 3)

    trames = list(_trames(texte))
    return Referentiel(modules, profils, criteres, tuple(trames), bequilles, substitutions, vakog, niveaux)


def _trames(texte: str):
    if "**6 Trames réflexes :**" not in texte:
        raise ReferentielError("Section « 6 Trames réflexes » introuvable")
    bloc = texte.split("**6 Trames réflexes :**", 1)[1].split("\n## ", 1)[0]
    reflexes = re.findall(r"^\s*- \*(.+?)\* \((.+?)\)\.?\s*$", bloc, re.M)
    _verifier("trames réflexes", reflexes, 6)
    for (nom_brut, usage), (cle, ident) in zip(reflexes, _TRAMES_REFLEXES):
        if cle not in nom_brut:
            raise ReferentielError(f"Trame inattendue : {nom_brut}")
        nom, etapes = _etapes(nom_brut)
        yield Trame(ident, nom, etapes, usage)

    m = re.search(r"\*BLUF \(Bottom Line Up Front\)\* : (.+?)\.?\s*$", texte, re.M)
    if not m:
        raise ReferentielError("Trame BLUF introuvable")
    yield Trame("bluf", "BLUF", ("Bottom Line Up Front",), m.group(1))

    m = re.search(r"Triptyque \*(Position – Objectif – Enjeu)\* \((.+?)\)", texte)
    if not m:
        raise ReferentielError("Triptyque Position – Objectif – Enjeu introuvable")
    yield Trame("poe", "Position-Objectif-Enjeu", _etapes(m.group(1))[1], m.group(2))

    m = re.search(r"formule : \*« (.+?) »\*", texte)
    if not m:
        raise ReferentielError("Formule pitch introuvable")
    yield Trame("pitch", "Formule pitch < 30 s", (m.group(1),), "pitch de moins de 30 secondes")

    ligne = _ligne(texte, "Diagnostic SAMBA")
    etapes = tuple(re.findall(r"\*([A-Z][a-z]+)\*", ligne.split(":**", 1)[-1].split(".")[0]))
    _verifier("étapes SAMBA", etapes, 5)
    yield Trame("samba", "SAMBA", etapes, "diagnostic de découverte, approche dirigeant")


@lru_cache(maxsize=4)
def _charger(chemin: str) -> Referentiel:
    return parser(Path(chemin).read_text(encoding="utf-8"))


def charger_referentiel(chemin: str | Path | None = None) -> Referentiel:
    return _charger(str(chemin or REFERENTIEL_PATH))
