"""Adaptateur Google Gemini (generateContent). La clé passe en en-tête, jamais dans l'URL."""
from __future__ import annotations

from urllib.parse import quote

from .remote import RemoteEngine


class GeminiEngine(RemoteEngine):
    name = "gemini"
    libelle = "Gemini"
    modele_defaut = "gemini-2.5-flash"
    base_url = "https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent"

    def requete(self, systeme, messages, max_tokens=400):
        url = self.base_url.format(modele=quote(self.modele, safe=".-_"))
        headers = {"x-goog-api-key": self._cle_api, "Content-Type": "application/json"}
        body = {
            "systemInstruction": {"parts": [{"text": systeme}]},
            "contents": [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                         for m in messages],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        return url, headers, body

    def extraire(self, reponse):
        return "".join(p.get("text", "") for p in reponse["candidates"][0]["content"]["parts"])
