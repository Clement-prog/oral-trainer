"""API HTTP sur 127.0.0.1, port éphémère, base `:memory:`, aucun réseau externe (CA-6)."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from oral_trainer.engines import get_engine
from oral_trainer.engines.remote import TransportError
from oral_trainer.server import App, creer_serveur
from oral_trainer.storage import Storage

CLE = "sk-test-SECRET-1234567890"
ENJEU = "Obtenir un budget de 40 k€ du COMEX"


class FauxFournisseur:
    """Remplace le réseau : répond comme Claude, ou échoue si `panne` est vrai."""
    def __init__(self):
        self.panne = False
        self.appels = 0

    def __call__(self, url, headers, body):
        self.appels += 1
        if self.panne:
            raise TransportError(401)
        return {"content": [{"type": "text", "text": "Votre prix est indéfendable."}]}


class ServeurTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fournisseur = FauxFournisseur()
        cls.storage = Storage.memoire()

        def fabrique(nom, cle_api=None, modele=None):
            return get_engine(nom, cle_api=cle_api, modele=modele, transport=cls.fournisseur)

        cls.serveur = creer_serveur(App(cls.storage, engine_factory=fabrique), "127.0.0.1", 0)
        cls.base = "http://127.0.0.1:%d" % cls.serveur.server_address[1]
        cls.thread = threading.Thread(target=cls.serveur.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()
        cls.thread.join(5)
        cls.storage.close()

    def setUp(self):
        self.fournisseur.panne = False
        self.bruts = []

    def appel(self, methode, chemin, corps=None, jeton=None, brut=None):
        donnees = brut if brut is not None else (json.dumps(corps).encode() if corps is not None else None)
        req = urllib.request.Request(self.base + chemin, data=donnees, method=methode)
        req.add_header("Content-Type", "application/json")
        if jeton:
            req.add_header("X-Session", jeton)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                status, texte, entetes = r.status, r.read().decode(), r.headers
        except urllib.error.HTTPError as e:
            status, texte, entetes = e.code, e.read().decode(), e.headers
        self.bruts.append(texte + str(entetes))
        return status, (json.loads(texte) if "json" in entetes.get("Content-Type", "") else texte), entetes

    def session(self, moteur="simulation", **extra):
        status, corps, _ = self.appel("POST", "/api/session", {"moteur": moteur, **extra})
        self.assertEqual(status, 201, corps)
        return corps["jeton"]

    def seance(self, jeton, pseudo="bob", **extra):
        self.appel("POST", "/api/apprenants", {"pseudo": pseudo})
        status, corps, _ = self.appel("POST", "/api/seances", {"pseudo": pseudo, "module_id": "m6", "enjeu": ENJEU,
                                                               **extra}, jeton)
        self.assertEqual(status, 201, corps)
        return corps

    # --- Routes de base -------------------------------------------------------------------------
    def test_health_et_entetes_securite(self):
        status, corps, entetes = self.appel("GET", "/api/health")
        self.assertEqual((status, corps["status"]), (200, "ok"))
        self.assertEqual(entetes["Content-Security-Policy"], "default-src 'self'")
        self.assertEqual(entetes["X-Content-Type-Options"], "nosniff")

    def test_referentiel_et_moteurs(self):
        _, ref, _ = self.appel("GET", "/api/referentiel")
        self.assertEqual((len(ref["modules"]), len(ref["profils"]), len(ref["criteres"])), (6, 8, 5))
        self.assertEqual([p["id"] for p in ref["pressions"]], ["bienveillant", "exigeant", "confrontation"])
        _, m, _ = self.appel("GET", "/api/moteurs")
        self.assertEqual({x["id"] for x in m["moteurs"]}, {"simulation", "claude", "openai", "gemini"})

    def test_erreurs_404_405_400_413(self):
        self.assertEqual(self.appel("GET", "/api/inconnu")[0], 404)
        self.assertEqual(self.appel("DELETE", "/api/health")[0], 405)
        self.assertEqual(self.appel("POST", "/api/session", brut=b"{pas du json")[0], 400)
        self.assertEqual(self.appel("POST", "/api/session", brut=b"[1, 2]")[0], 400)
        self.assertEqual(self.appel("POST", "/api/apprenants", brut=b'{"pseudo": "' + b"x" * 70000 + b'"}')[0], 413)

    def test_statique_anti_traversee(self):
        for chemin in ("/static/../STATE.md", "/static/%2e%2e/PROJECT.md", "/static/../../etc/passwd",
                       "/PROJECT.md", "/static/x.py", "/../STATE.md", "/%2e%2e/PROJECT.md",
                       "/..%2fSTATE.md", "/.git/config", "/static/.hidden.js", "/app.js%00.css",
                       "/oral_trainer/server.py", "/tests/test_web.py"):
            with self.subTest(chemin=chemin):
                self.assertEqual(self.appel("GET", chemin)[0], 404)

    # --- Sessions & profils ---------------------------------------------------------------------
    def test_session_simulation_et_validation(self):
        jeton = self.session()
        status, corps, _ = self.appel("GET", "/api/session", jeton=jeton)
        self.assertEqual((status, corps["moteur"], corps["cle_fournie"]), (200, "simulation", False))
        self.assertEqual(self.appel("GET", "/api/session")[0], 401)
        self.assertEqual(self.appel("POST", "/api/session", {"moteur": "mistral"})[0], 400)
        self.assertEqual(self.appel("POST", "/api/session", {"moteur": "claude"})[0], 400)
        self.assertEqual(self.appel("POST", "/api/session", {"moteur": "openai", "cle_api": CLE,
                                                            "modele": "a b"})[0], 400)
        self.assertEqual(self.appel("DELETE", "/api/session", jeton=jeton)[0], 200)
        self.assertEqual(self.appel("GET", "/api/session", jeton=jeton)[0], 401)

    def test_apprenant_creation_idempotente_et_progression(self):
        s1, a1, _ = self.appel("POST", "/api/apprenants", {"pseudo": "chloe"})
        s2, a2, _ = self.appel("POST", "/api/apprenants", {"pseudo": "chloe"})
        self.assertEqual((s1, s2, a1["id"]), (201, 200, a2["id"]))
        self.assertEqual(self.appel("POST", "/api/apprenants", {"pseudo": "<x>"})[0], 400)
        self.assertEqual(self.appel("GET", "/api/apprenants/inconnu")[0], 404)
        status, prog, _ = self.appel("GET", "/api/apprenants/chloe/progression")
        self.assertEqual(status, 200)
        self.assertEqual([m["niveau"] for m in prog["modules"]], ["shu"] * 6)
        _, liste, _ = self.appel("GET", "/api/apprenants")
        self.assertIn("chloe", [a["pseudo"] for a in liste["apprenants"]])

    # --- Séances & tours ------------------------------------------------------------------------
    def test_seance_defauts_du_module_et_validation(self):
        jeton = self.session()
        seance = self.seance(jeton, pseudo="dan")
        self.assertEqual((seance["profil_id"], seance["pression"], seance["trame_id"], seance["niveau"]),
                         ("manipulateur", "confrontation", "poe", "shu"))
        self.assertEqual(self.appel("GET", "/api/session", jeton=jeton)[1]["seance_id"], seance["id"])
        for mauvais in ({"module_id": "m9"}, {"profil_id": "zen"}, {"pression": "douce"}, {"enjeu": "court"},
                        {"trame_id": "xyz"}):
            with self.subTest(**mauvais):
                corps = {"pseudo": "dan", "module_id": "m6", "enjeu": ENJEU, **mauvais}
                self.assertEqual(self.appel("POST", "/api/seances", corps, jeton)[0], 400)
        self.assertEqual(self.appel("POST", "/api/seances", {"pseudo": "dan", "module_id": "m6", "enjeu": ENJEU})[0],
                         401)

    def test_tours_moteur_local_puis_abandon(self):
        jeton = self.session()
        seance = self.seance(jeton, pseudo="eve")
        chemin = f"/api/seances/{seance['id']}/tours"
        status, r, _ = self.appel("POST", chemin, {"texte": "Je propose un cadre privilégié.", "duree_ms": 4000}, jeton)
        self.assertEqual(status, 201, r)
        self.assertEqual((r["rang_apprenant"], r["replique"]["rang"], r["moteur"]), (1, 2, "simulation"))
        self.assertTrue(r["replique"]["texte"])
        self.assertEqual(self.appel("POST", chemin, {"texte": ""}, jeton)[0], 400)
        self.assertEqual(self.appel("POST", chemin, {"texte": "ok", "duree_ms": -1}, jeton)[0], 400)
        _, detail, _ = self.appel("GET", f"/api/seances/{seance['id']}")
        self.assertEqual([t["locuteur"] for t in detail["tours"]], ["apprenant", "interlocuteur"])
        self.assertEqual(detail["tours"][1]["tactique"], r["replique"]["tactique"])
        self.assertEqual(self.appel("POST", f"/api/seances/{seance['id']}/abandon", {}, jeton)[1]["statut"],
                         "abandonnee")
        self.assertEqual(self.appel("POST", chemin, {"texte": "encore"}, jeton)[0], 409)
        self.assertEqual(self.appel("POST", "/api/seances/99999/tours", {"texte": "x"}, jeton)[0], 404)

    def test_ca6_moteur_distant_cle_jamais_renvoyee_ni_journalisee(self):
        with self.assertLogs("oral_trainer.server", level="DEBUG") as journaux:
            jeton = self.session("claude", cle_api=CLE)
            self.appel("GET", "/api/session", jeton=jeton)
            seance = self.seance(jeton, pseudo="fay")
            chemin = f"/api/seances/{seance['id']}/tours"
            status, r, _ = self.appel("POST", chemin, {"texte": "Notre standard d'exigence a un coût."}, jeton)
            self.assertEqual(status, 201, r)
            self.assertEqual(r["replique"]["texte"], "Votre prix est indéfendable.")
            self.fournisseur.panne = True  # EF-04 : 502 neutre + bascule, séance conservée
            status, err, _ = self.appel("POST", chemin, {"texte": "Et maintenant ?"}, jeton)
            self.assertEqual((status, err["bascule"]), (502, "simulation"))
            jeton_local = self.session()
            status, r2, _ = self.appel("POST", chemin, {"texte": "Et maintenant ?"}, jeton_local)
            self.assertEqual((status, r2["rang_apprenant"], r2["moteur"]), (201, 3, "simulation"))
        self.assertGreater(self.fournisseur.appels, 0)
        for brut in self.bruts:
            self.assertNotIn(CLE, brut)
        for ligne in journaux.output:
            self.assertNotIn(CLE, ligne)


if __name__ == "__main__":
    unittest.main()


class RelanceServeurTest(unittest.TestCase):
    """Redémarrage immédiat sur le même port (TIME_WAIT) sans permettre deux écouteurs simultanés."""

    def demarrer(self, port):
        storage = Storage.memoire()
        serveur = creer_serveur(App(storage), "127.0.0.1", port)
        thread = threading.Thread(target=serveur.serve_forever, daemon=True)
        thread.start()
        return serveur, thread, storage

    def arreter(self, serveur, thread, storage):
        serveur.shutdown()
        serveur.server_close()
        thread.join(5)
        storage.close()

    def test_relance_immediate_et_port_non_partage(self):
        premier = self.demarrer(0)
        port = premier[0].server_address[1]
        try:
            # Le serveur ferme la connexion en premier → socket côté serveur en TIME_WAIT.
            with urllib.request.urlopen("http://127.0.0.1:%d/api/health" % port, timeout=5) as r:
                self.assertEqual(r.status, 200)
            with self.assertRaises(OSError):  # un second écouteur sur un port actif est refusé
                creer_serveur(App(Storage.memoire()), "127.0.0.1", port)
        finally:
            self.arreter(*premier)
        second = self.demarrer(port)  # échouait (EADDRINUSE) avec allow_reuse_address = False
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/api/health" % port, timeout=5) as r:
                self.assertEqual(r.status, 200)
        finally:
            self.arreter(*second)
