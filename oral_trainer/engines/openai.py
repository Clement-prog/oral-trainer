"""Adaptateur OpenAI (Chat Completions)."""
from __future__ import annotations

from .remote import RemoteEngine


class OpenAIEngine(RemoteEngine):
    name = "openai"
    libelle = "OpenAI"
    modele_defaut = "gpt-4.1-mini"
    url = "https://api.openai.com/v1/chat/completions"

    def requete(self, systeme, messages, max_tokens=400):
        headers = {"Authorization": f"Bearer {self._cle_api}", "Content-Type": "application/json"}
        body = {"model": self.modele, "max_completion_tokens": max_tokens,
                "messages": [{"role": "system", "content": systeme}, *messages]}
        return self.url, headers, body

    def extraire(self, reponse):
        return reponse["choices"][0]["message"]["content"]
