"""Sessions HTTP en mémoire (jeton opaque, TTL glissant, clé API jamais persistée — EF-03, P5)."""
from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field

from .config import SESSION_TTL_S

MASQUE = "****"


def masquer_cle(cle: str | None) -> str:
    return MASQUE if cle else ""


@dataclass(eq=False)
class Session:
    jeton: str
    moteur: str
    modele: str | None = None
    seance_id: int | None = None
    cree_le: float = 0.0
    vu_le: float = 0.0
    _cle_api: str | None = field(default=None, repr=False)

    @property
    def cle_api(self) -> str | None:
        return self._cle_api

    @property
    def cle_fournie(self) -> bool:
        return bool(self._cle_api)

    def public(self) -> dict:
        """Vue sérialisable : ne contient jamais la clé."""
        return {"moteur": self.moteur, "modele": self.modele, "cle_fournie": self.cle_fournie,
                "seance_id": self.seance_id}

    def __repr__(self) -> str:
        return (f"Session(jeton={self.jeton[:6]}…, moteur={self.moteur!r}, modele={self.modele!r}, "
                f"cle_api={masquer_cle(self._cle_api)!r}, seance_id={self.seance_id!r})")

    __str__ = __repr__

    def __getstate__(self):  # interdit toute sérialisation (pickle) qui embarquerait la clé
        raise TypeError("Une session n'est pas sérialisable.")


class SessionStore:
    def __init__(self, ttl_s: float = SESSION_TTL_S, horloge=time.monotonic):
        self.ttl_s = ttl_s
        self._horloge = horloge
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

    def creer(self, moteur: str, cle_api: str | None = None, modele: str | None = None) -> Session:
        t = self._horloge()
        session = Session(secrets.token_urlsafe(32), moteur, modele, cree_le=t, vu_le=t, _cle_api=cle_api or None)
        with self._lock:
            self._purger(t)
            self._sessions[session.jeton] = session
        return session

    def obtenir(self, jeton: str | None) -> Session | None:
        if not jeton:
            return None
        t = self._horloge()
        with self._lock:
            self._purger(t)
            session = self._sessions.get(jeton)
            if session is not None:
                session.vu_le = t  # TTL glissant
            return session

    def supprimer(self, jeton: str) -> bool:
        with self._lock:
            return self._sessions.pop(jeton, None) is not None

    def _purger(self, t: float) -> None:
        expirees = [j for j, s in self._sessions.items() if t - s.vu_le > self.ttl_s]
        for j in expirees:
            del self._sessions[j]

    def __len__(self) -> int:
        with self._lock:
            self._purger(self._horloge())
            return len(self._sessions)
