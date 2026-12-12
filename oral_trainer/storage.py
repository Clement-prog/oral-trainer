"""Persistance SQLite (schéma `docs/ARCHITECTURE.md` §4.5) — requêtes paramétrées uniquement.

Le chemin passe toujours par `config.resolve_db_path` (stockage isolé, ENF-01).
`data/` n'est créé qu'au premier `connect()` sur fichier ; les tests utilisent `:memory:`.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from .config import MEMORY, resolve_db_path

SCHEMA_VERSION = 1
NIVEAUX = ("shu", "ha", "ri")
STATUTS = ("en_cours", "evaluee", "abandonnee")
CRITERES = ("clarte", "vocal", "impact", "ecoute", "posture")
TYPES_EVALUATION = ("simulation", "ancrage")
PSEUDO_RE = re.compile(r"^\w[\w .\-]{1,39}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);

CREATE TABLE IF NOT EXISTS apprenant (
  id            INTEGER PRIMARY KEY,
  pseudo        TEXT NOT NULL UNIQUE,
  cree_le       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seance (
  id            INTEGER PRIMARY KEY,
  apprenant_id  INTEGER NOT NULL REFERENCES apprenant(id),
  module_id     TEXT NOT NULL CHECK (module_id IN ('m1','m2','m3','m4','m5','m6')),
  profil_id     TEXT NOT NULL,
  pression      TEXT NOT NULL CHECK (pression IN ('bienveillant','exigeant','confrontation')),
  enjeu         TEXT NOT NULL,
  trame_id      TEXT NOT NULL,
  moteur        TEXT NOT NULL,
  niveau        TEXT NOT NULL CHECK (niveau IN ('shu','ha','ri')),
  debut         TEXT NOT NULL,
  fin           TEXT,
  statut        TEXT NOT NULL DEFAULT 'en_cours'
);

CREATE TABLE IF NOT EXISTS tour (
  id            INTEGER PRIMARY KEY,
  seance_id     INTEGER NOT NULL REFERENCES seance(id) ON DELETE CASCADE,
  rang          INTEGER NOT NULL,
  locuteur      TEXT NOT NULL CHECK (locuteur IN ('apprenant','interlocuteur')),
  texte         TEXT NOT NULL,
  duree_ms      INTEGER,
  tactique      TEXT,
  UNIQUE (seance_id, rang)
);

CREATE TABLE IF NOT EXISTS evaluation (
  id            INTEGER PRIMARY KEY,
  seance_id     INTEGER NOT NULL REFERENCES seance(id) ON DELETE CASCADE,
  type          TEXT NOT NULL CHECK (type IN ('simulation','ancrage')),
  clarte        INTEGER NOT NULL CHECK (clarte BETWEEN 0 AND 4),
  vocal         INTEGER NOT NULL CHECK (vocal BETWEEN 0 AND 4),
  impact        INTEGER NOT NULL CHECK (impact BETWEEN 0 AND 4),
  ecoute        INTEGER NOT NULL CHECK (ecoute BETWEEN 0 AND 4),
  posture       INTEGER NOT NULL CHECK (posture BETWEEN 0 AND 4),
  total         INTEGER NOT NULL CHECK (total BETWEEN 0 AND 20),
  tics_json     TEXT NOT NULL,
  debrief_json  TEXT NOT NULL,
  cree_le       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS progression (
  apprenant_id  INTEGER NOT NULL REFERENCES apprenant(id),
  module_id     TEXT NOT NULL,
  niveau        TEXT NOT NULL CHECK (niveau IN ('shu','ha','ri')),
  maj_le        TEXT NOT NULL,
  PRIMARY KEY (apprenant_id, module_id)
);
"""


class ConflitError(Exception):
    """Violation d'unicité ou d'état (→ HTTP 409)."""


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(chemin: str | Path | None = None) -> sqlite3.Connection:
    resolu = resolve_db_path(chemin)  # lève ValueError AVANT toute création de fichier
    if resolu == MEMORY:
        conn = sqlite3.connect(MEMORY, check_same_thread=False)
    else:
        Path(resolu).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(resolu), check_same_thread=False)
        conn.execute("PRAGMA journal_mode = WAL")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrer(conn: sqlite3.Connection) -> None:
    """Migrations idempotentes numérotées via `schema_version`."""
    with conn:
        conn.executescript(SCHEMA)
        ligne = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
        if ligne[0] is None:
            conn.execute("INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,))


def _dict(ligne: sqlite3.Row | None) -> dict | None:
    return dict(ligne) if ligne is not None else None


class Storage:
    """Accès aux données ; sûr entre threads (verrou unique sur la connexion)."""

    def __init__(self, chemin: str | Path | None = None):
        self._conn = connect(chemin)
        self._lock = threading.RLock()
        migrer(self._conn)

    @classmethod
    def memoire(cls) -> "Storage":
        return cls(MEMORY)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _lire(self, sql: str, params=()) -> list[dict]:
        with self._lock:
            return [dict(l) for l in self._conn.execute(sql, params).fetchall()]

    def _un(self, sql: str, params=()) -> dict | None:
        with self._lock:
            return _dict(self._conn.execute(sql, params).fetchone())

    def version(self) -> int:
        return self._un("SELECT MAX(version) AS v FROM schema_version")["v"]

    # --- Apprenants (profils locaux pseudonymes) -------------------------------------------
    @staticmethod
    def valider_pseudo(pseudo: object) -> str:
        if not isinstance(pseudo, str) or not PSEUDO_RE.fullmatch(pseudo.strip()):
            raise ValueError("Pseudo invalide : 2 à 40 caractères (lettres, chiffres, espace, . _ -).")
        return pseudo.strip()

    def creer_apprenant(self, pseudo: str) -> dict:
        pseudo = self.valider_pseudo(pseudo)
        with self._lock:
            try:
                with self._conn:
                    cur = self._conn.execute(
                        "INSERT INTO apprenant (pseudo, cree_le) VALUES (?, ?)", (pseudo, maintenant())
                    )
            except sqlite3.IntegrityError:
                raise ConflitError(f"Pseudo déjà utilisé : {pseudo}") from None
            return self.apprenant(cur.lastrowid)

    def obtenir_ou_creer_apprenant(self, pseudo: str) -> tuple[dict, bool]:
        pseudo = self.valider_pseudo(pseudo)
        with self._lock:
            existant = self.apprenant_par_pseudo(pseudo)
            if existant:
                return existant, False
            return self.creer_apprenant(pseudo), True

    def apprenant(self, apprenant_id: int) -> dict | None:
        return self._un("SELECT * FROM apprenant WHERE id = ?", (apprenant_id,))

    def apprenant_par_pseudo(self, pseudo: str) -> dict | None:
        return self._un("SELECT * FROM apprenant WHERE pseudo = ?", (pseudo,))

    def apprenants(self) -> list[dict]:
        return self._lire("SELECT * FROM apprenant ORDER BY pseudo")

    # --- Séances & tours --------------------------------------------------------------------
    def creer_seance(self, *, apprenant_id: int, module_id: str, profil_id: str, pression: str,
                     enjeu: str, trame_id: str, moteur: str, niveau: str = "shu") -> dict:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO seance (apprenant_id, module_id, profil_id, pression, enjeu, trame_id,"
                " moteur, niveau, debut) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (apprenant_id, module_id, profil_id, pression, enjeu, trame_id, moteur, niveau, maintenant()),
            )
        return self.seance(cur.lastrowid)

    def seance(self, seance_id: int) -> dict | None:
        return self._un("SELECT * FROM seance WHERE id = ?", (seance_id,))

    def seances_apprenant(self, apprenant_id: int) -> list[dict]:
        return self._lire("SELECT * FROM seance WHERE apprenant_id = ? ORDER BY id", (apprenant_id,))

    def changer_statut(self, seance_id: int, statut: str) -> dict:
        if statut not in STATUTS:
            raise ValueError(f"Statut inconnu : {statut}")
        fin = None if statut == "en_cours" else maintenant()
        with self._lock, self._conn:
            self._conn.execute("UPDATE seance SET statut = ?, fin = ? WHERE id = ?", (statut, fin, seance_id))
        return self.seance(seance_id)

    def ajouter_tours(self, seance_id: int, tours: list[dict]) -> list[int]:
        """Ajoute des tours dans une seule transaction ; retourne leurs rangs."""
        rangs = []
        with self._lock, self._conn:
            rang = self._conn.execute(
                "SELECT COALESCE(MAX(rang), 0) FROM tour WHERE seance_id = ?", (seance_id,)
            ).fetchone()[0]
            for t in tours:
                rang += 1
                self._conn.execute(
                    "INSERT INTO tour (seance_id, rang, locuteur, texte, duree_ms, tactique)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (seance_id, rang, t["locuteur"], t["texte"], t.get("duree_ms"), t.get("tactique")),
                )
                rangs.append(rang)
        return rangs

    def tours(self, seance_id: int) -> list[dict]:
        return self._lire("SELECT * FROM tour WHERE seance_id = ? ORDER BY rang", (seance_id,))

    # --- Évaluations --------------------------------------------------------------------------
    def enregistrer_evaluation(self, seance_id: int, type_: str, notes: dict, tics: dict,
                               debrief: dict) -> dict:
        """Le total est **toujours** recalculé comme la somme des 5 critères (CA-4)."""
        if type_ not in TYPES_EVALUATION:
            raise ValueError(f"Type d'évaluation inconnu : {type_}")
        valeurs = []
        for critere in CRITERES:
            note = notes.get(critere)
            if not isinstance(note, int) or isinstance(note, bool) or not 0 <= note <= 4:
                raise ValueError(f"Note invalide pour {critere} : {note!r} (entier 0–4 attendu)")
            valeurs.append(note)
        total = sum(valeurs)
        if "total" in notes and notes["total"] != total:
            raise ValueError("Le total fourni ne correspond pas à la somme des critères.")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO evaluation (seance_id, type, clarte, vocal, impact, ecoute, posture, total,"
                " tics_json, debrief_json, cree_le) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (seance_id, type_, *valeurs, total, json.dumps(tics, ensure_ascii=False),
                 json.dumps(debrief, ensure_ascii=False), maintenant()),
            )
        return self._un("SELECT * FROM evaluation WHERE id = ?", (cur.lastrowid,))

    def evaluations(self, seance_id: int) -> list[dict]:
        return self._lire("SELECT * FROM evaluation WHERE seance_id = ? ORDER BY id", (seance_id,))

    def evaluations_module(self, apprenant_id: int, module_id: str, type_: str = "simulation") -> list[dict]:
        return self._lire(
            "SELECT e.* FROM evaluation e JOIN seance s ON s.id = e.seance_id"
            " WHERE s.apprenant_id = ? AND s.module_id = ? AND e.type = ? ORDER BY e.id",
            (apprenant_id, module_id, type_),
        )

    # --- Progression Shu-Ha-Ri ------------------------------------------------------------------
    def niveau(self, apprenant_id: int, module_id: str) -> str:
        ligne = self._un(
            "SELECT niveau FROM progression WHERE apprenant_id = ? AND module_id = ?", (apprenant_id, module_id)
        )
        return ligne["niveau"] if ligne else "shu"  # EF-11

    def definir_niveau(self, apprenant_id: int, module_id: str, niveau: str) -> None:
        if niveau not in NIVEAUX:
            raise ValueError(f"Niveau inconnu : {niveau}")
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO progression (apprenant_id, module_id, niveau, maj_le) VALUES (?, ?, ?, ?)"
                " ON CONFLICT (apprenant_id, module_id) DO UPDATE SET niveau = excluded.niveau,"
                " maj_le = excluded.maj_le",
                (apprenant_id, module_id, niveau, maintenant()),
            )

    def progression(self, apprenant_id: int) -> dict[str, str]:
        lignes = self._lire("SELECT module_id, niveau FROM progression WHERE apprenant_id = ?", (apprenant_id,))
        return {l["module_id"]: l["niveau"] for l in lignes}
