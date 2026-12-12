"""Moteur de débriefing phase 4 : axes d'amélioration concrets, validation du débrief distant, repli local (EF-40…45)."""
import json
import threading
import unittest
import urllib.error
import urllib.request

from oral_trainer import debrief as db
from oral_trainer import scoring
from oral_trainer.engines import EngineError, SimContext, Turn, get_engine
from oral_trainer.engines.remote import TOKENS_DEBRIEF, TransportError
from oral_trainer.server import App, creer_serveur
from oral_trainer.storage import Storage

CLE = "sk-test-SECRET-1234567890"
ENJEU = "Obtenir un budget de 40 k€ du COMEX"
ETALON = "Euh, du coup, en fait je pense que, euh, on pourrait peut-être…"
FAUTIF = ("Euh, du coup, pour être honnête, c'est un peu cher, je ne sais pas. Désolé, pardon, "
          "j'accepte de baisser le prix.")
BLUF = ("Je recommande d'investir 40 k€ dans la plateforme dès janvier. Concrètement, vous voyez le gain : "
        "six semaines de délai en moins et une marge solide. La prochaine étape : validons le budget aujourd'hui.")
SEANCE = {"id": 3, "module_id": "m6", "profil_id": "manipulateur", "pression": "confrontation",
          "enjeu": ENJEU, "trame_id": "poe", "niveau": "shu"}


def app(texte, **extra):
    return {"locuteur": "apprenant", "texte": texte, **extra}


def inter(texte, tactique="question_ouverte"):
    return {"locuteur": "interlocuteur", "texte": texte, "tactique": tactique}


def json_distant(originaux, reformulations=None, **extra):
    reformulations = reformulations or ["Regardons les faits : notre cadre privilégié protège votre marge.",
                                        "Ce que je vise : un accord ferme d'ici vendredi.",
                                        "Si vous validez le volume, alors nous ajustons le calendrier."]
    return json.dumps({"synthese": "Posture fragile, lexique à purger.",
                       "reformulations": [{"original": o, "reformulation": r, "regle": "substitutions lexicales"}
                                          for o, r in zip(originaux, reformulations)],
                       "commentaires": {"posture": "Trois excuses : vous cédez le cadre."}, **extra})


ORIGINAUX = ["pour être honnête, c'est un peu cher, je ne sais pas.", "Désolé, pardon",
             "j'accepte de baisser le prix."]


class FauxMoteur:
    name = "claude"

    def __init__(self, sortie=None, erreur=None):
        self.sortie, self.erreur, self.resumes = sortie, erreur, []

    def debrief(self, contexte, historique, resume):
        self.resumes.append(resume)
        if self.erreur:
            raise self.erreur
        return self.sortie


class AxesTest(unittest.TestCase):
    def test_axes_classes_priorite_en_tete_et_complets(self):
        tours = [inter("C'est trop cher.", "objection_prix"), app(FAUTIF)]
        carte = scoring.noter(tours, "m6", "poe")
        axes = db.axes_amelioration(carte, tours, "m6", "poe")
        self.assertTrue(1 <= len(axes) <= db.MAX_AXES)
        self.assertEqual(axes[0]["critere"], scoring.critere_le_plus_faible(carte.notes))
        self.assertEqual([a["rang"] for a in axes], list(range(1, len(axes) + 1)))
        cles = [(a["note"], scoring.CRITERE_IDS.index(a["critere"])) for a in axes]
        self.assertEqual(cles, sorted(cles))
        for a in axes:
            self.assertLess(a["note"], 4)
            self.assertEqual(a["gain_potentiel"], 4 - a["note"])
            self.assertTrue(a["constats"] and a["actions"] and a["exercice"] and a["indicateur"])

    def test_constats_chiffres_et_actions_concretes(self):
        tours = [app(FAUTIF)]
        carte = scoring.noter(tours, "m6", "poe")
        tous = db.axes_amelioration(carte, tours, "m6", "poe", max_axes=5)
        par_critere = {a["critere"]: a for a in tous}
        posture = " ".join(par_critere["posture"]["constats"] + par_critere["posture"]["actions"])
        self.assertIn("« pour être honnête »", posture)
        self.assertIn("regardons les faits", posture)
        self.assertIn("Merci pour votre patience", posture)
        ecoute = " ".join(par_critere["ecoute"]["actions"])
        self.assertIn("Si vous", ecoute)  # concession m6 → « si… alors »
        vocal = " ".join(par_critere["vocal"]["constats"])
        self.assertIn("« euh » ×1", vocal)

    def test_tactique_ignoree_riposte_specifique(self):
        tours = [inter("C'est trop cher.", "objection_prix"), app("Ah bon.")]
        carte = scoring.noter(tours, "m1", "bluf")
        ecoute = db._ecoute(scoring.an.phrases("Ah bon."), "Ah bon.", tours, "m1", "bluf",
                            scoring.charger_referentiel(), carte)
        self.assertTrue(any("isolez l'objection" in action for _, action in ecoute))

    def test_trame_etapes_manquantes_nommees(self):
        self.assertEqual(db.etapes_manquantes("Je recommande ce choix.", "bluf"), ["raison", "prochaine étape"])
        self.assertEqual(db.etapes_manquantes(BLUF, "bluf"), [])
        self.assertEqual(db.etapes_manquantes("Notre position est claire.", "poe"), ["Objectif", "Enjeu"])

    def test_points_forts_exclus_des_axes(self):
        tours = [app(BLUF)]
        carte = scoring.noter(tours, "m1", "bluf")
        forts = {p["critere"] for p in db.points_forts(carte)}
        axes = {a["critere"] for a in db.axes_amelioration(carte, tours, "m1", "bluf", max_axes=5)}
        self.assertTrue(forts)
        self.assertFalse(forts & axes)
        self.assertEqual(forts | axes, set(scoring.CRITERE_IDS))

    def test_reponse_vide_axe_generique(self):
        tours = [app("   ")]
        carte = scoring.noter(tours, "m1", "bluf")
        axes = db.axes_amelioration(carte, tours, "m1", "bluf")
        self.assertEqual(len(axes), 3)
        self.assertEqual(axes[0]["actions"], [scoring.PRIORITES["clarte"]])


class ValidationDistanteTest(unittest.TestCase):
    def setUp(self):
        self.tours = [app(FAUTIF)]
        self.locales = scoring.reformulations(self.tours, "poe", ENJEU)

    def test_json_conforme_entre_cloture(self):
        r = db.valider_distant("Voici :\n```json\n" + json_distant(ORIGINAUX) + "\n```", self.tours, self.locales)
        self.assertEqual(r["rejets"], 0)
        self.assertEqual([x["source"] for x in r["reformulations"]], ["distant"] * 3)
        self.assertEqual(r["synthese"], "Posture fragile, lexique à purger.")
        self.assertEqual(set(r["commentaires"]), {"posture"})

    def test_item_non_conforme_remplace_localement(self):
        sortie = json_distant(["Inventé de toutes pièces.", ORIGINAUX[1], ORIGINAUX[2]],
                              ["Euh, voilà.", "C'est un peu cher.", "Ce que je vise : un accord ferme."])
        r = db.valider_distant(sortie, self.tours, self.locales)
        self.assertEqual(r["rejets"], 2)
        self.assertEqual(r["reformulations"][0], {**self.locales[0], "source": "local"})
        self.assertEqual(r["reformulations"][2]["source"], "distant")

    def test_negation_rejetee(self):
        sortie = json_distant(ORIGINAUX, ["Je ne cède pas.", "Ce que je vise : un accord.", "Si vous signez, alors oui."])
        self.assertEqual(db.valider_distant(sortie, self.tours, self.locales)["rejets"], 1)

    def test_structures_invalides(self):
        for sortie in ("pas de json", "[1, 2]", "{mal formé}", json.dumps({"reformulations": []}),
                       json.dumps({"reformulations": [{"original": "x"}] * 3}),
                       json_distant(ORIGINAUX[:2])):
            with self.subTest(sortie=sortie[:30]), self.assertRaises(db.DebriefInvalide):
                db.valider_distant(sortie, self.tours, self.locales)

    def test_champs_trop_longs_et_notes_ignorees(self):
        sortie = json_distant(ORIGINAUX, synthese="x" * 1000, total=20, notes={"clarte": 4})
        r = db.valider_distant(sortie, self.tours, self.locales)
        self.assertNotIn("synthese", r)
        self.assertNotIn("total", r)
        self.assertNotIn("notes", r)


class ConstruireDebriefTest(unittest.TestCase):
    tours = [inter("Votre prix est indéfendable.", "objection_prix"), app(FAUTIF)]

    def test_local_complet(self):
        carte, d = db.construire_debrief(SEANCE, self.tours)
        self.assertEqual(d["source"], "local")
        self.assertNotIn("repli", d)
        self.assertEqual(len(d["reformulations"]), 3)
        self.assertEqual(d["axes"][0]["critere"], d["priorite"]["critere"])
        self.assertEqual(set(d["justifications"]), set(scoring.CRITERE_IDS))
        self.assertTrue(d["verdict"].startswith(f"{carte.total}/20"))
        json.dumps(d)  # persistable

    def test_moteur_local_sans_debrief_reste_local(self):
        _, d = db.construire_debrief(SEANCE, self.tours, moteur=get_engine("simulation"))
        self.assertEqual(d["source"], "local")

    def test_distant_enrichit_sans_toucher_la_note(self):  # EF-44
        carte_locale, _ = db.construire_debrief(SEANCE, self.tours)
        moteur = FauxMoteur(json_distant(ORIGINAUX, total=20))
        carte, d = db.construire_debrief(SEANCE, self.tours, moteur=moteur)
        self.assertEqual(carte.notes, carte_locale.notes)
        self.assertEqual(d["source"], "claude")
        self.assertEqual(d["synthese"], "Posture fragile, lexique à purger.")
        self.assertEqual(moteur.resumes[0]["total"], carte.total)
        self.assertTrue(moteur.resumes[0]["defauts"])

    def test_repli_sur_erreur_moteur_ou_sortie_invalide(self):
        for moteur in (FauxMoteur(erreur=EngineError("Clé API refusée par Claude.")), FauxMoteur("blabla")):
            with self.subTest(moteur=moteur.sortie):
                _, d = db.construire_debrief(SEANCE, self.tours, moteur=moteur)
                self.assertEqual(d["source"], "local")
                self.assertIn("local utilisé", d["repli"])
                self.assertNotIn(CLE, json.dumps(d))


class RemoteDebriefTest(unittest.TestCase):
    def test_prompt_json_notes_fixees_et_cle_en_entete(self):
        appels = []

        def transport(url, headers, body):
            appels.append((url, headers, body))
            return {"content": [{"type": "text", "text": json_distant(ORIGINAUX)}]}

        moteur = get_engine("claude", cle_api=CLE, transport=transport)
        ctx = SimContext(3, "m6", "manipulateur", "confrontation", ENJEU, "poe")
        resume = {"total": 7, "notes": {"clarte": 2, "vocal": 1, "impact": 2, "ecoute": 1, "posture": 1},
                  "trame": "Position-Objectif-Enjeu", "priorite": "Maîtrise vocale", "defauts": ["2 béquilles"]}
        texte = moteur.debrief(ctx, [Turn("apprenant", FAUTIF)], resume)
        self.assertIn("reformulations", texte)
        _, headers, body = appels[0]
        self.assertEqual(body["max_tokens"], TOKENS_DEBRIEF)
        self.assertIn("JSON", body["system"])
        self.assertIn("total 7/20", body["system"])
        self.assertNotIn(CLE, body["system"] + json.dumps(body["messages"]))
        self.assertEqual(headers["x-api-key"], CLE)

    def test_erreur_transport_neutre(self):
        def transport(url, headers, body):
            raise TransportError(429)

        moteur = get_engine("openai", cle_api=CLE, transport=transport)
        with self.assertRaises(EngineError) as e:
            moteur.debrief(SimContext(1, "m1", "pragmatique", "exigeant", ENJEU, "bluf"), [], {
                "total": 0, "notes": {}, "trame": "BLUF", "priorite": "Clarté"})
        self.assertNotIn(CLE, e.exception.message)


class EvaluationApiTest(unittest.TestCase):
    """POST /api/seances/{id}/evaluation avec une session Claude (faux transport, aucun réseau)."""

    @classmethod
    def setUpClass(cls):
        cls.storage = Storage.memoire()
        cls.mode = {"debrief": json_distant(ORIGINAUX)}

        def transport(url, headers, body):
            if body.get("max_tokens") == TOKENS_DEBRIEF:
                return {"content": [{"type": "text", "text": cls.mode["debrief"]}]}
            return {"content": [{"type": "text", "text": "Votre prix est indéfendable."}]}

        def fabrique(nom, cle_api=None, modele=None):
            return get_engine(nom, cle_api=cle_api, modele=modele, transport=transport)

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

    def appel(self, methode, chemin, corps=None, jeton=None):
        req = urllib.request.Request(self.base + chemin, method=methode,
                                     data=json.dumps(corps).encode() if corps is not None else None)
        req.add_header("Content-Type", "application/json")
        if jeton:
            req.add_header("X-Session", jeton)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def evaluer(self, pseudo, moteur="claude"):
        corps = {"moteur": moteur, **({"cle_api": CLE} if moteur != "simulation" else {})}
        jeton = self.appel("POST", "/api/session", corps)[1]["jeton"]
        self.appel("POST", "/api/apprenants", {"pseudo": pseudo})
        status, seance = self.appel("POST", "/api/seances", {"pseudo": pseudo, "module_id": "m6", "enjeu": ENJEU},
                                    jeton)
        self.assertEqual(status, 201, seance)
        self.appel("POST", f"/api/seances/{seance['id']}/tours", {"texte": FAUTIF}, jeton)
        status, ev = self.appel("POST", f"/api/seances/{seance['id']}/evaluation", {}, jeton)
        self.assertEqual(status, 201, ev)
        return seance, ev

    def test_debrief_distant_persiste_et_note_identique(self):
        self.mode["debrief"] = json_distant(ORIGINAUX)
        seance, ev = self.evaluer("ana")
        self.assertEqual(ev["debrief"]["source"], "claude")
        self.assertEqual(ev["total"], sum(ev["notes"].values()))
        self.assertTrue(ev["debrief"]["axes"])
        _, relu = self.appel("GET", f"/api/seances/{seance['id']}/evaluation")
        self.assertEqual(relu["debrief"]["reformulations"], ev["debrief"]["reformulations"])
        _, ev_local = self.evaluer("bea", moteur="simulation")
        self.assertEqual(ev_local["debrief"]["source"], "local")
        self.assertEqual(ev_local["notes"], ev["notes"])  # même texte → même note, quel que soit le moteur

    def test_sortie_distante_invalide_repli_local(self):
        self.mode["debrief"] = "Je ne peux pas produire de JSON."
        _, ev = self.evaluer("cyr")
        self.assertEqual(ev["debrief"]["source"], "local")
        self.assertIn("non conforme", ev["debrief"]["repli"])
        self.assertEqual(len(ev["debrief"]["reformulations"]), 3)


if __name__ == "__main__":
    unittest.main()
