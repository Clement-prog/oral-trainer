"""Phase 5 — ancrage et progression Shu-Ha-Ri (EF-50…54, CA-7)."""
import unittest

from oral_trainer import ancrage

NOTES = {"clarte": 3, "vocal": 1, "impact": 1, "ecoute": 4, "posture": 2}


class AncrageTest(unittest.TestCase):
    def test_consigne_critere_le_plus_faible(self):
        c = ancrage.consigne(NOTES, "BLUF")
        self.assertEqual((c["critere"], c["note_avant"], c["duree_s"]), ("vocal", 1, 90))
        self.assertIn("silence plein de 3 s", c["consigne"])
        self.assertIn("BLUF", ancrage.consigne({**NOTES, "clarte": 0}, "BLUF")["consigne"])

    def test_renoter_seul_critere(self):
        avant = ancrage.renoter("vocal", "Euh, du coup, euh, en fait.", None, "m1", "bluf")
        apres = ancrage.renoter("vocal", "Je recommande ce plan. Il sécurise la marge.", None, "m1", "bluf")
        self.assertLess(avant, apres)
        with self.assertRaises(ValueError):
            ancrage.renoter("charisme", "x", None, "m1", "bluf")


class ShuHaRiTest(unittest.TestCase):
    def suite(self, totaux, niveau="shu"):
        historique = []
        for t in totaux:
            historique.append(t)
            niveau = ancrage.nouveau_niveau(niveau, historique)
        return niveau

    def test_ca7_promotion_puis_retrogradation(self):
        self.assertEqual(self.suite([15, 14, 16]), "ha")
        self.assertEqual(self.suite([15, 14, 16, 9, 10, 8]), "shu")

    def test_moins_de_3_evaluations(self):
        self.assertEqual(ancrage.nouveau_niveau("ha", [2, 3]), "ha")

    def test_un_seul_niveau_a_la_fois_et_ri(self):
        self.assertEqual(ancrage.nouveau_niveau("shu", [20, 20, 20]), "ha")
        derniere = {"clarte": 4, "vocal": 4, "impact": 3, "ecoute": 3, "posture": 4}
        self.assertEqual(ancrage.nouveau_niveau("ha", [17, 18, 18], derniere), "ri")
        self.assertEqual(ancrage.nouveau_niveau("ha", [17, 18, 18], {**derniere, "vocal": 2}), "ha")
        self.assertEqual(ancrage.nouveau_niveau("ri", [5, 5, 5]), "ha")
        self.assertEqual(ancrage.nouveau_niveau("shu", [5, 5, 5]), "shu")
        with self.assertRaises(ValueError):
            ancrage.nouveau_niveau("dan", [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
