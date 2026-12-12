"""Socle des adaptateurs distants : transport HTTPS injectable (urllib), erreurs neutres."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from ..config import ENGINE_TIMEOUT_S
from ..parametres import planifier_tactique
from ..sessions import masquer_cle
from .base import EngineError, Reply, SimContext, Turn, numero_tour
from .prompts import prompt_debrief, prompt_interlocuteur

MAX_REPLIQUE = 1200
MAX_DEBRIEF = 6000  # caractères acceptés pour le JSON de débrief
TOKENS_DEBRIEF = 1200


class TransportError(Exception):
    def __init__(self, status: int | None = None):
        super().__init__(f"HTTP {status}" if status else "réseau")
        self.status = status


def transport_urllib(url: str, headers: dict, body: dict, timeout: float = ENGINE_TIMEOUT_S) -> dict:
    """POST JSON en HTTPS ; n'expose jamais les en-têtes (donc la clé) dans ses erreurs."""
    if not url.startswith("https://"):
        raise TransportError(None)
    requete = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(requete, timeout=timeout) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise TransportError(e.code) from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise TransportError(None) from None


class RemoteEngine:
    """Classe de base : les sous-classes définissent url/en-têtes/corps/lecture de la réponse."""
    name = "distant"
    libelle = "Distant"
    cle_requise = True
    modele_defaut = ""

    def __init__(self, cle_api: str | None = None, modele: str | None = None, transport=None):
        if not cle_api:
            raise EngineError(f"Clé API requise pour {self.libelle}.")
        self._cle_api = cle_api
        self.modele = modele or self.modele_defaut
        self._transport = transport or transport_urllib

    def __repr__(self) -> str:
        return f"{type(self).__name__}(modele={self.modele!r}, cle_api={masquer_cle(self._cle_api)!r})"

    # À surcharger ----------------------------------------------------------------------------
    def requete(self, systeme: str, messages: list[dict], max_tokens: int = 400) -> tuple[str, dict, dict]:
        raise NotImplementedError

    def extraire(self, reponse: dict) -> str:
        raise NotImplementedError

    # Commun -----------------------------------------------------------------------------------
    @staticmethod
    def messages(historique: list[Turn]) -> list[dict]:
        """Apprenant → `user`, interlocuteur → `assistant` ; commence toujours par `user`."""
        messages = [{"role": "user" if t.locuteur == "apprenant" else "assistant", "content": t.texte}
                    for t in historique]
        if not messages or messages[0]["role"] != "user":
            messages.insert(0, {"role": "user", "content": "[Début de la simulation]"})
        return messages

    def completer(self, systeme: str, messages: list[dict], max_tokens: int = 400,
                  max_chars: int = MAX_REPLIQUE) -> str:
        url, headers, body = self.requete(systeme, messages, max_tokens)
        try:
            reponse = self._transport(url, headers, body)
        except TransportError as e:
            raise EngineError(self._message_erreur(e.status)) from None
        except Exception:
            raise EngineError(self._message_erreur(None)) from None
        try:
            texte = self.extraire(reponse).strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            texte = ""
        if not texte:
            raise EngineError(f"Réponse inattendue de {self.libelle}.")
        return texte[:max_chars]

    def reply(self, contexte: SimContext, historique: list[Turn]) -> Reply:
        tactique = planifier_tactique(contexte.pression, max(numero_tour(historique), 1), contexte.seance_id)
        texte = self.completer(prompt_interlocuteur(contexte, tactique), self.messages(historique))
        return Reply(texte, tactique)

    def debrief(self, contexte: SimContext, historique: list[Turn], resume: dict) -> str:
        """Débrief qualitatif (EF-42) : renvoie le texte brut, validé ensuite par `debrief.valider_distant`.

        La note n'est jamais demandée au LLM : elle lui est fournie (EF-44).
        """
        transcription = "\n".join(f"{'APPRENANT' if t.locuteur == 'apprenant' else 'INTERLOCUTEUR'} : {t.texte}"
                                  for t in historique)
        messages = [{"role": "user", "content": "Transcription de la simulation :\n" + transcription}]
        return self.completer(prompt_debrief(contexte, resume), messages, TOKENS_DEBRIEF, MAX_DEBRIEF)

    def _message_erreur(self, status: int | None) -> str:
        if status in (401, 403):
            return f"Clé API refusée par {self.libelle}."
        if status == 429:
            return f"Quota ou limite de débit atteint chez {self.libelle}."
        return f"{self.libelle} est momentanément indisponible."
