"""Schéma SQLite, contraintes, cascade, progression — bases `:memory:` uniquement."""
import json
import sqlite3
import unittest
from pathlib import Path

from oral_trainer.storage import ConflitError, Storage

NOTES = {"clarte": 4, "vocal": 3, "impact": 2, "ecoute": 4, "posture": 1}


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.s = Storage.memoire()
        self.a = self.s.creer_apprenant("alice")
        self.seance = self.s.creer_seance(apprenant_id=self.a["id"], module_id="m5", profil_id="orgueilleux",
                                          pression="confrontation", enjeu="Recadrer un collaborateur",
                                          trame_id="calm", moteur="simulation")

    def tearDown(self):
        self.s.close()

    def test_schema_et_version_idempotents(self):
        from oral_trainer.storage import migrer
        migrer(self.s._conn)
        self.assertEqual(self.s.version(), 1)
        tables = {r["name"] for r in self.s._lire("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue({"apprenant", "seance", "tour", "evaluation", "progression", "schema_version"} <= tables)

    def test_refus_hors_projet_sans_creer_de_fichier(self):
        with self.assertRaises(ValueError):
            Storage("/tmp/oral_trainer_test.sqlite")
        self.assertFalse(Path("/tmp/oral_trainer_test.sqlite").exists())

    def test_apprenant_pseudo_valide_et_unique(self):
        with self.assertRaises(ConflitError):
            self.s.creer_apprenant("alice")
        for pseudo in ("", "a", "x" * 41, "<script>", None):
            with self.assertRaises(ValueError):
                self.s.creer_apprenant(pseudo)
        a, cree = self.s.obtenir_ou_creer_apprenant("alice")
        self.assertFalse(cree)
        self.assertEqual(a["id"], self.a["id"])

    def test_seance_contraintes_check(self):
        self.assertEqual(self.seance["statut"], "en_cours")
        self.assertEqual(self.seance["niveau"], "shu")
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.creer_seance(apprenant_id=self.a["id"], module_id="m7", profil_id="x", pression="exigeant",
                                enjeu="e", trame_id="t", moteur="simulation")
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.creer_seance(apprenant_id=999, module_id="m1", profil_id="x", pression="exigeant",
                                enjeu="e", trame_id="t", moteur="simulation")

    def test_tours_rangs_et_cascade(self):
        rangs = self.s.ajouter_tours(self.seance["id"], [
            {"locuteur": "apprenant", "texte": "Bonjour", "duree_ms": 1200},
            {"locuteur": "interlocuteur", "texte": "Allez-y.", "tactique": "question_ouverte"}])
        self.assertEqual(rangs, [1, 2])
        self.assertEqual(self.s.ajouter_tours(self.seance["id"], [{"locuteur": "apprenant", "texte": "Suite"}]), [3])
        with self.assertRaises(sqlite3.IntegrityError):
            self.s.ajouter_tours(self.seance["id"], [{"locuteur": "coach", "texte": "?"}])
        self.assertEqual(len(self.s.tours(self.seance["id"])), 3)  # transaction annulée
        self.s.enregistrer_evaluation(self.seance["id"], "simulation", NOTES, {}, {})
        with self.s._conn:
            self.s._conn.execute("DELETE FROM seance WHERE id = ?", (self.seance["id"],))
        self.assertEqual(self.s.tours(self.seance["id"]), [])
        self.assertEqual(self.s.evaluations(self.seance["id"]), [])

    def test_evaluation_total_toujours_egal_a_la_somme(self):
        e = self.s.enregistrer_evaluation(self.seance["id"], "simulation", NOTES, {"euh": 2}, {"note": "ok"})
        self.assertEqual(e["total"], 14)
        self.assertEqual(json.loads(e["tics_json"]), {"euh": 2})
        with self.assertRaises(ValueError):
            self.s.enregistrer_evaluation(self.seance["id"], "simulation", {**NOTES, "total": 20}, {}, {})
        for mauvais in ({**NOTES, "vocal": 5}, {**NOTES, "vocal": -1}, {**NOTES, "vocal": 2.5},
                        {**NOTES, "vocal": True}, {k: v for k, v in NOTES.items() if k != "vocal"}):
            with self.assertRaises(ValueError):
                self.s.enregistrer_evaluation(self.seance["id"], "simulation", mauvais, {}, {})
        with self.assertRaises(sqlite3.IntegrityError):  # double protection côté base
            with self.s._conn:
                self.s._conn.execute(
                    "INSERT INTO evaluation (seance_id, type, clarte, vocal, impact, ecoute, posture, total,"
                    " tics_json, debrief_json, cree_le) VALUES (?, 'simulation', 5, 0, 0, 0, 0, 5, '{}', '{}', 'x')",
                    (self.seance["id"],))
        for ligne in self.s._lire("SELECT * FROM evaluation"):  # CA-4
            self.assertEqual(ligne["total"], sum(ligne[c] for c in NOTES))

    def test_progression_par_defaut_shu_puis_upsert(self):
        self.assertEqual(self.s.niveau(self.a["id"], "m5"), "shu")
        self.s.definir_niveau(self.a["id"], "m5", "ha")
        self.s.definir_niveau(self.a["id"], "m5", "ri")
        self.assertEqual(self.s.progression(self.a["id"]), {"m5": "ri"})
        with self.assertRaises(ValueError):
            self.s.definir_niveau(self.a["id"], "m5", "maitre")

    def test_statut_et_evaluations_module(self):
        self.s.enregistrer_evaluation(self.seance["id"], "simulation", NOTES, {}, {})
        self.s.enregistrer_evaluation(self.seance["id"], "ancrage", NOTES, {}, {})
        self.assertEqual(len(self.s.evaluations_module(self.a["id"], "m5")), 1)
        fini = self.s.changer_statut(self.seance["id"], "evaluee")
        self.assertEqual(fini["statut"], "evaluee")
        self.assertIsNotNone(fini["fin"])
        with self.assertRaises(ValueError):
            self.s.changer_statut(self.seance["id"], "perdue")


if __name__ == "__main__":
    unittest.main()
