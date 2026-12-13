"""Frontend `web/` (Lot G) : fichiers servis, conformité CSP, routes API existantes, charte, Web Speech API."""
import re
import shutil
import subprocess
import unittest
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from oral_trainer.server import Handler

from test_parcours import ServeurLocal

WEB = Path(__file__).resolve().parent.parent / "web"


class _Collecteur(HTMLParser):
    def __init__(self):
        super().__init__()
        self.balises = []

    def handle_starttag(self, tag, attrs):
        self.balises.append((tag, dict(attrs)))


def balises():
    p = _Collecteur()
    p.feed((WEB / "index.html").read_text(encoding="utf-8"))
    return p.balises


class FichiersWebTest(unittest.TestCase):
    def setUp(self):
        self.js = (WEB / "app.js").read_text(encoding="utf-8")
        self.css = (WEB / "styles.css").read_text(encoding="utf-8")

    def test_csp_aucun_script_style_ni_gestionnaire_inline(self):
        for tag, attrs in balises():
            self.assertNotIn("style", attrs, tag)
            self.assertFalse([a for a in attrs if a.startswith("on")], tag)
            if tag == "script":
                self.assertTrue(attrs.get("src", "").startswith("static/"), attrs)
            if tag in ("link", "script"):
                cible = attrs.get("href") or attrs.get("src")
                # Relatif (sans « / » initial) : reste sous un préfixe reverse-proxy comme /oral/.
                self.assertTrue(cible.startswith("static/"), cible)
                self.assertTrue((WEB / cible.removeprefix("static/")).is_file(), cible)
        html = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(html, r"<script>(?!</script>)")
        self.assertNotIn("<style", html)

    def test_structure_5_phases_et_accessibilite(self):
        ids = {attrs.get("id") for _, attrs in balises()}
        for ecran in ("accueil", "phase1", "phase2", "phase3", "phase4", "phase5", "bilan"):
            self.assertIn(f"ecran-{ecran}", ids)
            self.assertIn(f'"{ecran}"', self.js)
        self.assertEqual(balises()[0], ("html", {"lang": "fr"}))
        self.assertTrue(any(a.get("aria-live") for _, a in balises()))  # ENF-05
        self.assertTrue(any(a.get("role") == "alert" for _, a in balises()))
        self.assertIn(("input", {"id": "cle-api", "name": "cle-api", "type": "password", "autocomplete": "off",
                                 "spellcheck": "false"}), balises())  # EF-02

    def test_routes_appelees_existent_cote_serveur(self):
        appels = re.findall(r'api\("(GET|POST|DELETE)", `?"?([^"`]+?)[`"][,)]', self.js)
        self.assertGreaterEqual(len(appels), 12)
        routes = [(m, re.compile(r)) for m, r, _ in Handler.ROUTES]
        for methode, chemin in appels:
            concret = re.sub(r"\$\{[^}]+\}", "1", chemin).split("?")[0]
            with self.subTest(appel=f"{methode} {chemin}"):
                self.assertTrue(any(m == methode and r.fullmatch(concret) for m, r in routes), concret)
        for route in ("/api/onboarding", "/cadrage", "/demarrer", "/tours", "/evaluation", "/ancrage", "/progression"):
            self.assertIn(route, self.js)

    def test_web_speech_api_et_repli_texte(self):
        for attendu in ("SpeechRecognition", "webkitSpeechRecognition", '"fr-FR"', "interimResults",
                        "speechSynthesis", "SpeechSynthesisUtterance", "mode saisie texte", "Continuer en simulation locale"):
            self.assertIn(attendu, self.js)

    def test_appels_api_relatifs_au_document(self):
        # Sous /oral/, fetch("/api/…") sortirait du préfixe : tout passe par urlApi (document.baseURI).
        self.assertIn("fetch(urlApi(chemin)", self.js)
        self.assertIn("document.baseURI", self.js)
        self.assertEqual(len(re.findall(r"\bfetch\(", self.js)), 1)

    def test_securite_client(self):
        self.assertFalse("localStorage" in self.js, "localStorage")  # EF-03
        self.assertFalse("sessionStorage" in self.js, "sessionStorage")
        self.assertFalse("innerHTML" in self.js, "innerHTML")  # rendu via textContent uniquement
        self.assertFalse("eval(" in self.js, "eval(")

    def test_charte(self):  # ENF-09
        self.assertIn("#EA580C", self.css)
        self.assertIn("#0F172A", self.css)
        self.assertIn("prefers-reduced-motion", self.css)
        self.assertIn(":focus-visible", self.css)

    @unittest.skipUnless(shutil.which("node"), "node absent : vérification syntaxique JS ignorée")
    def test_syntaxe_javascript(self):
        r = subprocess.run(["node", "--check", str(WEB / "app.js")], capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 0, r.stderr)


class ServiceStatiqueTest(ServeurLocal):
    def test_index_et_ressources_servies(self):
        for chemin, type_attendu in (("/", "text/html"), ("/static/app.js", "javascript"),
                                     ("/static/styles.css", "text/css"), ("/static/favicon.svg", "image/svg")):
            with self.subTest(chemin=chemin):
                with urllib.request.urlopen(self.base + chemin, timeout=5) as r:
                    self.assertEqual(r.status, 200)
                    self.assertIn(type_attendu, r.headers["Content-Type"])
                    self.assertEqual(r.headers["Content-Security-Policy"], "default-src 'self'")
                    self.assertTrue(r.read())

    def test_ressources_sans_prefixe_static(self):
        # Reverse-proxy à préfixe (Caddy retire /oral) : le navigateur peut demander /styles.css.
        for chemin, type_attendu in (("/styles.css", "text/css"), ("/app.js", "javascript"),
                                     ("/favicon.svg", "image/svg"), ("/index.html", "text/html"),
                                     ("/static/", "text/html")):
            with self.subTest(chemin=chemin):
                with urllib.request.urlopen(self.base + chemin, timeout=5) as r:
                    self.assertEqual(r.status, 200)
                    self.assertIn(type_attendu, r.headers["Content-Type"])
                    self.assertEqual(r.headers["Content-Security-Policy"], "default-src 'self'")
                    self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
                    self.assertEqual(r.read(), (WEB / ("index.html" if chemin == "/static/" else
                                                       chemin.rsplit("/", 1)[-1])).read_bytes())


if __name__ == "__main__":
    unittest.main()
