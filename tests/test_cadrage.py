"""Phase 2 (cadrage, EF-20…26) et paramètres de la phase 3 (CDC §5.1)."""
import unittest

from oral_trainer import cadrage, simulation

SEANCE = {"id": 7, "module_id": "m5", "profil_id": "paranoiaque", "pression": "exigeant",
          "enjeu": "Recadrer un collaborateur en retard.", "trame_id": "calm", "niveau": "shu"}


class CadrageTest(unittest.TestCase):
    def test_contenu_complet_niveau_shu(self):
        c = cadrage.construire(SEANCE)
        self.assertEqual(c["trame"]["mode"], "detaille")
        self.assertEqual(c["trame"]["etapes"], ["Clarifier", "Accueillir", "Lancer", "Mettre en cohérence"])
        self.assertIn("recadrer un collaborateur en retard", c["trame"]["exemple"])
        self.assertEqual(len(c["profil"]["leviers"]), 3)  # EF-21
        self.assertEqual([len(k["mots"]) for k in c["vakog"]["canaux"]], [2, 2, 2, 2])  # EF-22
        self.assertIn("30 %", c["vakog"]["equilibre"])
        self.assertEqual(len(c["lexique"]["substitutions"]), 3)  # EF-23
        self.assertIn("négation", c["lexique"]["regle_negation"])
        self.assertEqual(c["brief"]["duree_s"], 60)  # EF-25
        self.assertIn("AMP", c["brief"]["amp"])
        self.assertNotIn("ratio_ecoute", c)
        self.assertIn("interruption franche au milieu de l'argument", c["pression"]["tactiques"])

    def test_niveaux_ha_et_ri(self):  # EF-26
        self.assertIn("variante_profil", cadrage.construire({**SEANCE, "niveau": "ha"})["trame"])
        ri = cadrage.construire({**SEANCE, "niveau": "ri"})["trame"]
        self.assertEqual(ri["mode"], "rappel")
        self.assertNotIn("etapes", ri)

    def test_m3_et_m6_ratio_et_negociation(self):  # EF-24
        self.assertIn("70 %", cadrage.construire({**SEANCE, "module_id": "m3", "trame_id": "samba"})["ratio_ecoute"])
        m6 = cadrage.construire({**SEANCE, "module_id": "m6", "trame_id": "poe"})
        self.assertIn("80–85 %", m6["ratio_ecoute"])
        self.assertIn("Si vous acceptez X, alors", m6["negociation"]["regle"])
        self.assertIn("BATNA", m6["negociation"]["batna"])

    def test_pitch_et_bluf_guides(self):
        self.assertEqual(len(cadrage.construire({**SEANCE, "trame_id": "pitch"})["trame"]["etapes"]), 4)
        self.assertEqual(len(cadrage.construire({**SEANCE, "trame_id": "bluf"})["trame"]["etapes"]), 3)


class SimulationTest(unittest.TestCase):
    def test_parametres_5_1(self):
        self.assertEqual(simulation.parametres("m6"),
                         {"duree_s": 300, "alerte_s": 240, "tours_max": 6, "silence_plein_ms": 3000})
        self.assertEqual(set(simulation.DUREE_S), {f"m{i}" for i in range(1, 7)})

    def test_ouverture_deterministe_et_fin(self):
        self.assertEqual(simulation.ouverture(SEANCE), simulation.ouverture(dict(SEANCE)))
        self.assertTrue(simulation.ouverture({**SEANCE, "module_id": "m1"}))
        tours = [{"locuteur": "apprenant", "texte": "x"}] * 3
        self.assertFalse(simulation.fin_suggeree("m5", tours))
        self.assertTrue(simulation.fin_suggeree("m1", tours))


if __name__ == "__main__":
    unittest.main()
