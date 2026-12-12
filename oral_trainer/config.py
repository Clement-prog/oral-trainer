"""Configuration et garde-fou de périmètre (ENF-01, CA-5).

Rien ne doit être écrit hors de la racine du projet : tout chemin de base SQLite
passe par `resolve_db_path`, qui refuse les chemins externes, `..` et liens symboliques
sortants.
"""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DATA_DIR / "oral_trainer.sqlite"
REFERENTIEL_PATH = PROJECT_ROOT / "REFERENTIEL_PEDAGOGIQUE.md"
WEB_DIR = PROJECT_ROOT / "web"
MEMORY = ":memory:"
ENV_DB = "ORAL_TRAINER_DB"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
SESSION_TTL_S = 2 * 3600
MAX_BODY_BYTES = 64 * 1024
ENGINE_TIMEOUT_S = 30.0


def resolve_db_path(valeur: str | os.PathLike | None = None) -> str | Path:
    """Retourne `":memory:"` ou un chemin absolu résolu **sous** `PROJECT_ROOT`.

    - `None` → variable d'environnement `ORAL_TRAINER_DB` si définie, sinon `DEFAULT_DB_PATH` ;
    - chemin relatif → interprété depuis `PROJECT_ROOT` (pas depuis le répertoire courant) ;
    - lève `ValueError` si le chemin résolu sort du projet, vise la racine elle-même ou `.git`.
    """
    if valeur is None:
        valeur = os.environ.get(ENV_DB) or DEFAULT_DB_PATH
    if str(valeur) == MEMORY:
        return MEMORY
    if not str(valeur).strip():
        raise ValueError("Chemin de base vide.")
    chemin = Path(valeur).expanduser()
    if not chemin.is_absolute():
        chemin = PROJECT_ROOT / chemin
    racine = PROJECT_ROOT.resolve()
    resolu = chemin.resolve()
    if resolu == racine or not resolu.is_relative_to(racine):
        raise ValueError(f"Chemin de base refusé (hors du projet) : {valeur}")
    if resolu.is_relative_to(racine / ".git"):
        raise ValueError("Chemin de base refusé (dépôt git).")
    return resolu
