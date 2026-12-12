"""Parseur du référentiel : 6 modules, 8 profils, 5 critères, béquilles, substitutions (P3)."""
import unittest

from oral_trainer import parametres
from oral_trainer.referentiel import ReferentielError, charger_referentiel, parser
from oral_trainer.config import REFERENTIEL_PATH


class ReferentielTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = charger_referentiel()

    def test_6_modules(self):
        self.assertEqual(self.ref.ids("modules"), ("m1", "m2", "m3", "m4", "m5", "m6"))
        self.assertIn("Négociation Hardball", self.ref.module("m6").nom)

    def test_8_profils_avec_calibrage(self):
        self.assertEqual(self.ref.ids("profils"), (
            "securitaire", "econome", "orgueilleux", "exclusif", "affectif", "pragmatique",
            "paranoiaque", "manipulateur"))
        self.assertEqual(self.ref.profil("paranoiaque").leviers, ("phrases ultra-courtes", "strictement factuelles"))

    def test_5_criteres_sur_4(self):
        self.assertEqual(self.ref.ids("criteres"), ("clarte", "vocal", "impact", "ecoute", "posture"))
        self.assertEqual(self.ref.critere("vocal").nom, "Maîtrise vocale et tempo")
        self.assertEqual(sum(c.bareme for c in self.ref.criteres), 20)

    def test_bequilles_et_substitutions(self):
        self.assertEqual(self.ref.bequilles, ("euh", "du coup", "en fait"))
        interdits = {s.interdit: s.recommande for s in self.ref.substitutions}
        self.assertEqual(set(interdits), {"réduction", "un peu cher", "pour être honnête"})
        self.assertIn("condition dédiée", interdits["réduction"])

    def test_trames_et_etapes(self):
        self.assertEqual(self.ref.trame("calm").etapes, ("Clarifier", "Accueillir", "Lancer", "Mettre en cohérence"))
        self.assertEqual(self.ref.trame("4i").etapes, ("Info", "Impact", "Invitation", "Implication"))
        self.assertEqual(self.ref.trame("poe").etapes, ("Position", "Objectif", "Enjeu"))
        self.assertEqual(self.ref.trame("samba").etapes, ("Situation", "Acheteur", "Motivation", "Budget", "Agenda"))
        self.assertIn("bluf", self.ref.ids("trames"))

    def test_vakog_et_shu_ha_ri(self):
        self.assertEqual([c.id for c in self.ref.vakog], ["v", "a", "k", "og"])
        self.assertIn("saisir", self.ref.vakog[2].mots)
        self.assertEqual(self.ref.ids("niveaux"), ("shu", "ha", "ri"))

    def test_parametres_coherents_avec_le_referentiel(self):
        for module in self.ref.ids("modules"):
            self.assertIn(parametres.TRAME_PAR_MODULE[module], self.ref.ids("trames"))
            self.assertIn(parametres.PROFIL_PAR_MODULE[module], self.ref.ids("profils"))
            self.assertIn(parametres.PRESSION_PAR_MODULE[module], parametres.PRESSIONS)

    def test_as_dict_serialisable(self):
        import json
        d = json.loads(json.dumps(self.ref.as_dict(), ensure_ascii=False))
        self.assertEqual(len(d["modules"]), 6)
        self.assertIn("calibrage", d["profils"][0])

    def test_echec_explicite_si_forme_change(self):
        texte = REFERENTIEL_PATH.read_text(encoding="utf-8").replace("*Module 6 — ", "*Mod 6 — ")
        with self.assertRaises(ReferentielError):
            parser(texte)

    def test_inconnu_leve_keyerror(self):
        with self.assertRaises(KeyError):
            self.ref.module("m7")


class TactiquesTest(unittest.TestCase):
    def test_frequence_par_pression(self):
        neutre = parametres.TACTIQUE_NEUTRE
        self.assertEqual([parametres.planifier_tactique("bienveillant", t, 1) == neutre for t in (1, 2, 3)],
                         [True, True, False])
        self.assertNotEqual(parametres.planifier_tactique("exigeant", 2, 1), neutre)
        for t in range(1, 7):
            self.assertNotEqual(parametres.planifier_tactique("confrontation", t, 1), neutre)

    def test_tactiques_autorisees_et_deterministes(self):
        for pression, autorisees in parametres.TACTIQUES_PAR_PRESSION.items():
            for t in range(1, 10):
                tactique = parametres.planifier_tactique(pression, t, 42)
                self.assertIn(tactique, autorisees)
                self.assertEqual(tactique, parametres.planifier_tactique(pression, t, 42))
        self.assertTrue(set(parametres.TACTIQUE_LIBELLES) >= set(parametres.TACTIQUES_PAR_PRESSION["confrontation"]))

    def test_pression_inconnue(self):
        with self.assertRaises(ValueError):
            parametres.planifier_tactique("extreme", 1, 1)


if __name__ == "__main__":
    unittest.main()
