"""Adaptateur Anthropic Claude (API Messages)."""
from __future__ import annotations

from .remote import RemoteEngine


class ClaudeEngine(RemoteEngine):
    name = "claude"
    libelle = "Claude"
    modele_defaut = "claude-sonnet-5-5"
    url = "https://api.anthropic.com/v1/messages"
    version_api = "2023-06-01"

    def requete(self, systeme, messages, max_tokens=400):
        headers = {"x-api-key": self._cle_api, "anthropic-version": self.version_api,
                   "content-type": "application/json"}
        body = {"model": self.modele, "max_tokens": max_tokens, "system": systeme, "messages": messages}
        return self.url, headers, body

    def extraire(self, reponse):
        return "".join(b.get("text", "") for b in reponse["content"] if b.get("type") == "text")
