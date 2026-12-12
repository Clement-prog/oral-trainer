"""Analyse lexicale (CDC §6.2) : béquilles, négations, VAKOG, débit, ratio de parole."""
import unittest

from oral_trainer import analyse as an

ETALON = "Euh, du coup, en fait je pense que, euh, on pourrait peut-être…"


class BequillesTest(unittest.TestCase):
    def test_ca2_phrase_etalon_quatre_tics(self):
        self.assertEqual(an.compter_bequilles(ETALON), {"euh": 2, "du coup": 1, "en fait": 1})

    def test_casse_et_frontieres_de_mots(self):
        self.assertEqual(an.compter_bequilles("EUH. Du Coup !")["euh"], 1)
        self.assertEqual(an.compter_bequilles("Le peuh, l'euhphorie, en faites")["euh"], 0)
        self.assertEqual(an.compter_bequilles("Il en faisait trop")["en fait"], 0)

    def test_mots_et_phrases(self):
        self.assertEqual(len(an.mots("L'idée est simple, concrète.")), 4)
        self.assertEqual(an.phrases("Un. Deux ? Trois !"), ["Un.", "Deux ?", "Trois !"])


class LexiqueTest(unittest.TestCase):
    def test_negations_directes(self):
        self.assertEqual(len(an.negations("Je ne veux pas. Il n'y a jamais eu ça. Pas de souci.")), 3)
        self.assertEqual(an.negations("Nous avançons, pas à pas."), [])
        self.assertEqual(len(an.negations("Ce n'est pas de chance")), 1)  # pas de double compte

    def test_vakog_reference_et_flexions(self):
        v = an.mots_vakog("Vous voyez le tableau clair, c'est concrètement solide et je sens que ça résonne.")
        self.assertTrue(v["v"] and v["k"] and v["og"] and v["a"])
        self.assertFalse(any(an.mots_vakog("Maintenant ils sont d'accord.").values()))

    def test_proscrits_excuses_agressifs(self):
        self.assertEqual(an.mots_proscrits("Pour être honnête, c'est un peu cher, sans réduction."),
                         ["réduction", "un peu cher", "pour être honnête"])
        self.assertEqual(an.nb_excuses("Désolé. Pardon, excusez-moi."), 3)
        self.assertTrue(an.marqueurs_agressifs("Vous avez tort."))

    def test_questions_concessions_precautions(self):
        self.assertTrue(an.est_question_ouverte("Comment voyez-vous la suite"))
        self.assertTrue(an.est_question_ouverte("Et qu'est-ce qui bloque ?"))
        self.assertFalse(an.est_question_ouverte("Vous êtes d'accord ?"))
        self.assertEqual(len(an.concessions_sans_contrepartie("D'accord pour une remise de 5 %.")), 1)
        self.assertEqual(an.concessions_sans_contrepartie(
            "Si vous signez sur trois ans, alors j'accepte un geste commercial."), [])
        self.assertTrue(an.commence_par_precaution("Alors voilà"))
        self.assertFalse(an.commence_par_precaution("Alorsque"))


class MesuresTest(unittest.TestCase):
    def test_debit_et_taux(self):
        m = an.analyser(["un deux trois quatre euh"] * 2, [3000, None])
        self.assertEqual((m.nb_mots, m.nb_tics, m.tics_pour_100), (10, 2, 20.0))
        self.assertEqual(m.debit_mpm, 100.0)  # 5 mots en 3 s
        self.assertIsNone(an.analyser(["texte saisi"]).debit_mpm)

    def test_ratio_parole(self):
        tours = [{"locuteur": "interlocuteur", "texte": "un deux trois"}, {"locuteur": "apprenant", "texte": "un"}]
        self.assertEqual(an.ratio_parole(tours), 25.0)
        self.assertIsNone(an.ratio_parole(tours[1:]))


if __name__ == "__main__":
    unittest.main()
