"""Parcours 5 phases via l'API HTTP (127.0.0.1, port éphémère, base `:memory:`, aucun réseau) — CA-1."""
import json
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

from oral_trainer.server import App, creer_serveur
from oral_trainer.storage import Storage

ENJEU = "Obtenir un budget de 40 k€ du COMEX"
REPONSE = ("Je recommande d'investir 40 k€ dès janvier. Concrètement, vous voyez le gain : une marge solide "
           "et six semaines gagnées. Prochaine étape : validons le budget aujourd'hui.")


class ServeurLocal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = Storage.memoire()
        cls.serveur = creer_serveur(App(cls.storage), "127.0.0.1", 0)
        cls.base = "http://127.0.0.1:%d" % cls.serveur.server_address[1]
        cls.thread = threading.Thread(target=cls.serveur.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()
        cls.thread.join(5)
        cls.storage.close()

    def appel(self, methode, chemin, corps=None, jeton=None):
        donnees = json.dumps(corps).encode() if corps is not None else None
        req = urllib.request.Request(self.base + chemin, data=donnees, method=methode)
        req.add_header("Content-Type", "application/json")
        if jeton:
            req.add_header("X-Session", jeton)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                status, texte, entetes = r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            status, texte, entetes = e.code, e.read(), e.headers
        if "json" in entetes.get("Content-Type", ""):
            return status, json.loads(texte)
        return status, texte

    def preparer(self, pseudo):
        self.assertIn(self.appel("POST", "/api/apprenants", {"pseudo": pseudo})[0], (200, 201))
        status, session = self.appel("POST", "/api/session", {"moteur": "simulation"})
        self.assertEqual(status, 201)
        return session["jeton"]

    def onboarding(self, jeton, pseudo, reponses):
        status, r = self.appel("POST", "/api/onboarding", {"pseudo": pseudo, "reponses": reponses}, jeton)
        self.assertEqual(status, 201, r)
        return r


class ParcoursTest(ServeurLocal):
    def question(self, reponses):
        status, q = self.appel("GET", "/api/onboarding/questions?" + urllib.parse.urlencode(reponses))
        self.assertEqual(status, 200, q)
        return q

    def test_ca1_parcours_complet_m1_sans_reseau(self):
        jeton = self.preparer("ana")
        # Phase 1 : questions adaptatives jusqu'à la fin, Q2bis comprise (CA-8 via HTTP)
        reponses, vues = {}, []
        choix = {"q1": "imprevu", "q2": "inconnu", "q2bis": "passer", "q3": "exigeant", "q4": ENJEU}
        while True:
            q = self.question(reponses)
            if q["termine"]:
                break
            vues.append(q["question"]["id"])
            self.assertEqual(q["total"], 5 if reponses.get("q2") == "inconnu" else 4)
            reponses[q["question"]["id"]] = choix[q["question"]["id"]]
        self.assertEqual(vues, ["q1", "q2", "q2bis", "q3", "q4"])
        r = self.onboarding(jeton, "ana", reponses)
        seance = r["seance"]
        self.assertEqual((seance["module_id"], seance["profil_id"], seance["trame_id"], seance["niveau"]),
                         ("m1", "pragmatique", "bluf", "shu"))
        self.assertEqual(r["recapitulatif"]["profil"]["calibrage"], "simplicité, gain de temps")
        sid = seance["id"]

        # Phase 2 : cadrage
        status, c = self.appel("GET", f"/api/seances/{sid}/cadrage")
        self.assertEqual((status, c["trame"]["id"], c["brief"]["duree_s"]), (200, "bluf", 60))

        # Phase 3 : ouverture (idempotente) puis 3 tours (m1 → fin suggérée)
        status, d = self.appel("POST", f"/api/seances/{sid}/demarrer", {})
        self.assertEqual((status, d["parametres"]["tours_max"], len(d["tours"])), (200, 3, 1))
        self.assertEqual(d["tours"][0]["locuteur"], "interlocuteur")
        self.assertEqual(len(self.appel("POST", f"/api/seances/{sid}/demarrer", {})[1]["tours"]), 1)
        for i in range(3):
            texte = "Euh, du coup, " + REPONSE if i == 0 else REPONSE
            status, t = self.appel("POST", f"/api/seances/{sid}/tours", {"texte": texte, "duree_ms": 15000}, jeton)
            self.assertEqual(status, 201, t)
            self.assertEqual(t["analyse"]["tics_cumul"]["euh"], 1)  # EF-33
            self.assertEqual(t["fin_suggeree"], i == 2)

        # Phase 4 : évaluation /20 persistée, puis 409
        status, ev = self.appel("POST", f"/api/seances/{sid}/evaluation", {})
        self.assertEqual(status, 201, ev)
        self.assertEqual(ev["total"], sum(ev["notes"].values()))
        self.assertEqual(len(ev["criteres"]), 5)
        self.assertTrue(all(c["phrase"] for c in ev["criteres"]))
        self.assertEqual(len(ev["debrief"]["reformulations"]), 3)
        self.assertEqual(ev["tics"], {"euh": 1, "du coup": 1, "en fait": 0})
        self.assertEqual(ev["niveau"]["apres"], "shu")
        self.assertEqual(self.appel("POST", f"/api/seances/{sid}/evaluation", {})[0], 409)
        self.assertEqual(self.appel("GET", f"/api/seances/{sid}/evaluation")[1]["total"], ev["total"])
        self.assertEqual(self.appel("GET", f"/api/seances/{sid}")[1]["statut"], "evaluee")
        self.assertEqual(self.appel("POST", f"/api/seances/{sid}/tours", {"texte": "encore"}, jeton)[0], 409)

        # Phase 5 : ancrage sur le critère le plus faible
        status, a = self.appel("GET", f"/api/seances/{sid}/ancrage")
        self.assertEqual((status, a["duree_s"], a["resultat"]), (200, 90, None))
        self.assertEqual(a["note_avant"], min(ev["notes"].values()))
        status, res = self.appel("POST", f"/api/seances/{sid}/ancrage", {"texte": REPONSE})
        self.assertEqual(status, 201, res)
        self.assertEqual((res["critere"], res["avant"]), (a["critere"], a["note_avant"]))
        self.assertEqual(res["delta"], res["apres"] - res["avant"])
        self.assertEqual(self.appel("POST", f"/api/seances/{sid}/ancrage", {"texte": REPONSE})[0], 409)
        self.assertIsNotNone(self.appel("GET", f"/api/seances/{sid}/ancrage")[1]["resultat"])
        types = [e["type"] for e in self.storage.evaluations(sid)]
        self.assertEqual(types, ["simulation", "ancrage"])

        # Bilan
        _, prog = self.appel("GET", "/api/apprenants/ana/progression")
        m1 = next(m for m in prog["modules"] if m["module_id"] == "m1")
        self.assertEqual((m1["notes"], m1["niveau"]), ([ev["total"]], "shu"))
        self.assertTrue(m1["recommandation"])

    def test_ca7_progression_via_api(self):
        jeton = self.preparer("ben")
        niveaux = []
        for _ in range(3):
            sid = self.onboarding(jeton, "ben", {"q1": "limite", "q2": "orgueilleux", "q3": "confrontation",
                                                 "q4": ENJEU})["seance"]["id"]
            self.appel("POST", f"/api/seances/{sid}/demarrer", {})
            self.appel("POST", f"/api/seances/{sid}/tours", {"texte": REPONSE}, jeton)
            niveaux.append(self.appel("POST", f"/api/seances/{sid}/evaluation", {})[1]["niveau"]["apres"])
        self.assertEqual(niveaux[:2], ["shu", "shu"])
        self.assertEqual(niveaux[2], "ha")  # moyenne ≥ 14 sur 3 évaluations m5
        sid = self.onboarding(jeton, "ben", {"q1": "limite", "q2": "orgueilleux", "q3": "exigeant",
                                             "q4": ENJEU})["seance"]["id"]
        self.assertEqual(self.appel("GET", f"/api/seances/{sid}/cadrage")[1]["niveau"], "ha")

    def test_erreurs_et_garde_fous(self):
        jeton = self.preparer("cyd")
        self.assertEqual(self.appel("GET", "/api/onboarding/questions?q1=inconnue")[0], 400)
        self.assertEqual(self.appel("POST", "/api/onboarding", {"pseudo": "cyd", "reponses": {"q1": "pitch"}},
                                    jeton)[0], 400)
        self.assertEqual(self.appel("POST", "/api/onboarding", {"pseudo": "cyd", "reponses": {}})[0], 401)
        self.assertEqual(self.appel("POST", "/api/onboarding", {"pseudo": "nul", "reponses": {}}, jeton)[0], 404)
        sid = self.onboarding(jeton, "cyd", {"q1": "pitch", "q2": "exclusif", "q3": "bienveillant",
                                             "q4": ENJEU})["seance"]["id"]
        self.assertEqual(self.appel("POST", f"/api/seances/{sid}/evaluation", {})[0], 400)  # aucun tour
        self.assertEqual(self.appel("GET", f"/api/seances/{sid}/ancrage")[0], 404)  # pas encore évaluée
        self.assertEqual(self.appel("GET", f"/api/seances/{sid}/evaluation")[0], 404)
        self.appel("POST", f"/api/seances/{sid}/abandon", {})
        self.assertEqual(self.appel("POST", f"/api/seances/{sid}/evaluation", {})[0], 409)  # EF-36
        self.assertEqual(self.appel("POST", f"/api/seances/{sid}/demarrer", {})[0], 409)
        self.assertEqual(self.appel("GET", "/api/seances/99999/cadrage")[0], 404)


if __name__ == "__main__":
    unittest.main()
