"""Notation /20 déterministe (CDC §6.1–6.3, CA-2, CA-3, CA-4)."""
import unittest

from oral_trainer import scoring
from oral_trainer.storage import Storage

ETALON = "Euh, du coup, en fait je pense que, euh, on pourrait peut-être…"
BLUF = ("Je recommande d'investir 40 k€ dans la plateforme dès janvier. Concrètement, vous voyez le gain : "
        "six semaines de délai en moins et une marge solide. La prochaine étape : validons le budget aujourd'hui.")


def app(texte, **extra):
    return {"locuteur": "apprenant", "texte": texte, **extra}


def inter(texte, tactique="question_ouverte"):
    return {"locuteur": "interlocuteur", "texte": texte, "tactique": tactique}


class NotationTest(unittest.TestCase):
    def test_ca2_etalon_vocal_au_plus_1(self):
        carte = scoring.noter([app(ETALON)], "m1", "bluf")
        self.assertLessEqual(carte.notes["vocal"], 1)
        self.assertEqual(carte.tics, {"euh": 2, "du coup": 1, "en fait": 1})

    def test_ca3_bluf_sans_tic_ni_negation_au_moins_16(self):
        carte = scoring.noter([inter("Où en êtes-vous ?"), app(BLUF)], "m1", "bluf")
        self.assertGreaterEqual(carte.total, 16, carte.justifications)
        self.assertEqual(carte.total, sum(carte.notes.values()))

    def test_bornes_et_reponse_vide(self):
        carte = scoring.noter([app("   ")], "m6", "poe")
        self.assertEqual(carte.total, 0)
        pire = scoring.noter([app("Pour être honnête, c'est un peu cher, désolé, pardon, une réduction ? "
                                  "Vous avez tort. D'accord pour baisser, je ne sais pas, je ne veux pas.")],
                             "m6", "poe")
        for note in pire.notes.values():
            self.assertTrue(0 <= note <= 4)
        self.assertEqual(pire.notes["posture"], 0)
        self.assertLessEqual(pire.notes["ecoute"], 2)

    def test_vocal_bareme_et_debit(self):
        self.assertEqual([scoring.note_vocal_bareme(x) for x in (0, 1, 3, 5, 8, 9)], [4, 4, 3, 2, 1, 0])
        lent = scoring.noter([app(BLUF, duree_ms=60000)], "m1", "bluf")  # ~40 mots/min
        self.assertEqual(lent.notes["vocal"], 3)

    def test_clarte_precaution_et_trame(self):
        carte = scoring.noter([app("Alors, bon. On verra.")], "m5", "calm")
        self.assertLessEqual(carte.notes["clarte"], 2)
        self.assertEqual(scoring.taux_trame("Si je comprends bien, j'entends. Je propose. Notre objectif "
                                            "est cohérent.", "calm"), 1.0)

    def test_ecoute_m3_question_ouverte_et_ratio(self):
        sans = scoring.noter([inter("Allez-y."), app("Nous livrons une solution solide et rentable.")], "m3", "samba")
        avec = scoring.noter([inter("Je vous écoute, j'ai quatre minutes à vous consacrer pour comprendre."),
                              app("Comment se présente la situation ?")], "m3", "samba")
        self.assertLess(sans.notes["ecoute"], avec.notes["ecoute"])

    def test_tactique_ignoree(self):
        carte = scoring.noter([inter("C'est trop cher.", "objection_prix"), app("Ah.")], "m1", "bluf")
        self.assertLessEqual(carte.notes["ecoute"], 3)

    def test_critere_le_plus_faible_ordre_de_grille(self):
        self.assertEqual(scoring.critere_le_plus_faible(
            {"clarte": 3, "vocal": 2, "impact": 2, "ecoute": 4, "posture": 2}), "vocal")


class DebriefTest(unittest.TestCase):
    def test_trois_reformulations_et_priorite(self):
        tours = [app(ETALON + " Pour être honnête c'est un peu cher, je ne sais pas.")]
        carte = scoring.noter(tours, "m6", "poe")
        d = scoring.debrief(carte, tours, "poe", "Obtenir un budget de 40 k€ du COMEX")
        self.assertEqual(len(d["reformulations"]), 3)
        self.assertEqual(d["priorite"]["critere"], scoring.critere_le_plus_faible(carte.notes))
        for r in d["reformulations"]:
            self.assertNotIn("euh", r["reformulation"].lower())
            self.assertNotIn("un peu cher", r["reformulation"])
        self.assertTrue(d["verdict"].startswith(f"{carte.total}/20"))
        self.assertIn("regardons les faits", d["reformulations"][1]["reformulation"].lower())

    def test_nettoyer(self):
        self.assertEqual(scoring.nettoyer("Euh, du coup, on avance."), "On avance.")

    def test_ca4_total_persiste_egal_somme(self):
        storage = Storage.memoire()
        a = storage.creer_apprenant("zoe")
        s = storage.creer_seance(apprenant_id=a["id"], module_id="m1", profil_id="pragmatique",
                                 pression="exigeant", enjeu="Obtenir un budget", trame_id="bluf", moteur="simulation")
        for texte in (ETALON, BLUF, "Alors, je ne sais pas."):
            carte = scoring.noter([app(texte)], "m1", "bluf")
            ev = storage.enregistrer_evaluation(s["id"], "simulation", carte.notes, carte.tics, {})
            self.assertEqual(ev["total"], sum(ev[c] for c in ("clarte", "vocal", "impact", "ecoute", "posture")))
            self.assertEqual(ev["total"], carte.total)
        storage.close()


if __name__ == "__main__":
    unittest.main()
