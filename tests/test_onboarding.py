"""Phase 1 — onboarding adaptatif (CDC §3, EF-10…13, CA-8)."""
import unittest

from oral_trainer import onboarding as ob
from oral_trainer.parametres import PRESSION_PAR_MODULE, PROFIL_PAR_MODULE, TRAME_PAR_MODULE
from oral_trainer.referentiel import charger_referentiel

ENJEU = "Obtenir un budget de 40 k€ du COMEX"


class OnboardingTest(unittest.TestCase):
    def setUp(self):
        self.ref = charger_referentiel()

    def test_table_3_2_coherente_avec_referentiel(self):
        self.assertEqual(len(ob.SITUATIONS), 8)
        self.assertEqual({s.module_id for s in ob.SITUATIONS}, set(self.ref.ids("modules")))
        for s in ob.SITUATIONS:
            self.assertIn(s.trame_id, self.ref.ids("trames"))
            self.assertIn(s.profil_id, self.ref.ids("profils"))
        premiere = {}
        for s in ob.SITUATIONS:
            premiere.setdefault(s.module_id, s)
        for m, s in premiere.items():  # défauts du module = première ligne de la table
            self.assertEqual((s.trame_id, s.profil_id, s.pression),
                             (TRAME_PAR_MODULE[m], PROFIL_PAR_MODULE[m], PRESSION_PAR_MODULE[m]))
        self.assertEqual({p for _, _, p in ob.BESOINS}, set(self.ref.ids("profils")))

    def test_sequence_sans_q2bis(self):
        q = ob.question_suivante({})
        self.assertEqual((q["id"], len(q["options"])), ("q1", 8))
        q = ob.question_suivante({"q1": "negocier"})
        self.assertEqual(q["id"], "q2")
        self.assertEqual(q["options"][0]["id"], "manipulateur")  # profil pertinent en tête
        self.assertTrue(q["options"][0]["suggere"])
        self.assertEqual(q["options"][-1]["id"], ob.INCONNU)
        self.assertEqual(len(q["options"]), 9)
        q = ob.question_suivante({"q1": "negocier", "q2": "econome"})
        self.assertEqual(q["id"], "q3")
        self.assertEqual([o["id"] for o in q["options"] if o["suggere"]], ["confrontation"])
        q = ob.question_suivante({"q1": "negocier", "q2": "econome", "q3": "exigeant"})
        self.assertEqual((q["id"], q["type"], q["min"], q["max"]), ("q4", "texte", 10, 280))
        self.assertIsNone(ob.question_suivante({"q1": "negocier", "q2": "econome", "q3": "exigeant", "q4": ENJEU}))

    def test_ca8_je_ne_sais_pas_declenche_q2bis(self):
        q = ob.question_suivante({"q1": "feedback", "q2": ob.INCONNU})
        self.assertEqual(q["id"], "q2bis")
        self.assertEqual(ob.nombre_questions({"q2": ob.INCONNU}), 5)
        base = {"q1": "feedback", "q2": ob.INCONNU, "q3": "bienveillant", "q4": ENJEU}
        self.assertEqual(ob.resoudre({**base, "q2bis": ob.PASSER}).profil_id, "affectif")  # défaut du module
        self.assertEqual(ob.resoudre({**base, "q2bis": "faille"}).profil_id, "manipulateur")

    def test_resoudre_profil_de_seance(self):
        p = ob.resoudre({"q1": "limite", "q2": "paranoiaque", "q3": "exigeant", "q4": f"  {ENJEU}  "})
        self.assertEqual(p.as_dict(), {"situation_id": "limite", "module_id": "m5", "profil_id": "paranoiaque",
                                       "pression": "exigeant", "enjeu": ENJEU, "trame_id": "calm"})
        r = ob.recapitulatif(p, "shu")
        self.assertEqual(r["profil"]["calibrage"], "phrases ultra-courtes, strictement factuelles")
        self.assertEqual((r["module"]["id"], r["trame"]["nom"], r["niveau"]), ("m5", "CALM", "shu"))

    def test_validation(self):
        for mauvais in ({"q1": "x"}, {"q1": "pitch", "q2": "zen"}, {"q1": "pitch", "q2": "inconnu", "q2bis": "?"},
                        {"q1": "pitch", "q2": "exclusif", "q3": "douce"},
                        {"q1": "pitch", "q2": "exclusif", "q3": "exigeant", "q4": "court"}, []):
            with self.subTest(mauvais=mauvais), self.assertRaises(ob.OnboardingError):
                ob.question_suivante(mauvais)
        with self.assertRaises(ob.OnboardingError):
            ob.resoudre({"q1": "pitch"})


if __name__ == "__main__":
    unittest.main()
