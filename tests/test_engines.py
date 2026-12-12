"""Moteurs IA : local reproductible ; adaptateurs Claude/OpenAI/Gemini avec faux transport (aucun réseau)."""
import unittest

from oral_trainer.engines import MOTEURS, EngineError, SimContext, Turn, get_engine, lister_moteurs
from oral_trainer.engines.remote import TransportError, transport_urllib
from oral_trainer.parametres import TACTIQUES_PAR_PRESSION

CLE = "sk-test-SECRET-1234567890"
CTX = SimContext(seance_id=7, module_id="m6", profil_id="manipulateur", pression="confrontation",
                 enjeu="Obtenir un budget de 40 k€ du COMEX", trame_id="poe")
HISTO = [Turn("apprenant", "Nous proposons un cadre privilégié pour votre équipe commerciale")]


class FauxTransport:
    def __init__(self, reponse=None, erreur=None):
        self.reponse, self.erreur, self.appels = reponse, erreur, []

    def __call__(self, url, headers, body):
        self.appels.append((url, headers, body))
        if self.erreur:
            raise self.erreur
        return self.reponse


REPONSES = {
    "claude": {"content": [{"type": "text", "text": "C'est trop cher."}]},
    "openai": {"choices": [{"message": {"role": "assistant", "content": "C'est trop cher."}}]},
    "gemini": {"candidates": [{"content": {"parts": [{"text": "C'est trop cher."}]}}]},
}


class RegistreTest(unittest.TestCase):
    def test_quatre_moteurs_simulation_par_defaut(self):
        self.assertEqual(set(MOTEURS), {"simulation", "claude", "openai", "gemini"})
        liste = {m["id"]: m for m in lister_moteurs()}
        self.assertTrue(liste["simulation"]["defaut"])
        self.assertFalse(liste["simulation"]["cle_requise"])
        self.assertTrue(all(liste[n]["cle_requise"] for n in ("claude", "openai", "gemini")))
        self.assertEqual(liste["claude"]["modele_defaut"], "claude-sonnet-5-5")

    def test_moteur_inconnu_ou_cle_absente(self):
        with self.assertRaises(ValueError):
            get_engine("mistral")
        for nom in ("claude", "openai", "gemini"):
            with self.assertRaises(EngineError):
                get_engine(nom)


class LocalEngineTest(unittest.TestCase):
    def test_reproductible_et_tactique_autorisee(self):
        moteur = get_engine("simulation")
        r1, r2 = moteur.reply(CTX, HISTO), moteur.reply(CTX, HISTO)
        self.assertEqual(r1, r2)
        self.assertTrue(r1.texte)
        self.assertIn(r1.tactique, TACTIQUES_PAR_PRESSION["confrontation"])
        self.assertNotEqual(r1.tactique, "question_ouverte")  # confrontation : chaque tour

    def test_bienveillant_premier_tour_neutre_et_miroir(self):
        ctx = SimContext(1, "m2", "pragmatique", "bienveillant", "Présenter mon offre au salon", "pitch")
        self.assertEqual(get_engine("simulation").reply(ctx, HISTO).tactique, "question_ouverte")
        tactiques = set()
        for sid in range(30):
            ctx = SimContext(sid, "m2", "pragmatique", "bienveillant", "Présenter mon offre au salon", "pitch")
            histo = HISTO + [Turn("interlocuteur", "?"), Turn("apprenant", "x"), Turn("interlocuteur", "?"),
                             Turn("apprenant", "nous livrons en trois semaines")]
            r = get_engine("simulation").reply(ctx, histo)
            tactiques.add(r.tactique)
            if r.tactique == "effet_miroir":
                self.assertIn("en trois semaines", r.texte)
        self.assertTrue(tactiques <= {"demande_precision", "effet_miroir"})


class RemoteEngineTest(unittest.TestCase):
    def test_requetes_par_fournisseur(self):
        for nom in ("claude", "openai", "gemini"):
            with self.subTest(moteur=nom):
                t = FauxTransport(REPONSES[nom])
                r = get_engine(nom, cle_api=CLE, transport=t).reply(CTX, HISTO)
                self.assertEqual(r.texte, "C'est trop cher.")
                self.assertIn(r.tactique, TACTIQUES_PAR_PRESSION["confrontation"])
                url, headers, body = t.appels[0]
                self.assertTrue(url.startswith("https://"))
                self.assertNotIn(CLE, url)  # clé en en-tête uniquement
                self.assertIn(CLE, " ".join(headers.values()))
                self.assertIn("Manipulateur", str(body))  # persona transmise
                self.assertIn("Obtenir un budget", str(body))

    def test_formats_specifiques(self):
        t = FauxTransport(REPONSES["claude"])
        get_engine("claude", cle_api=CLE, transport=t).reply(CTX, HISTO)
        url, headers, body = t.appels[0]
        self.assertEqual(url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(headers["x-api-key"], CLE)
        self.assertIn("anthropic-version", headers)
        self.assertEqual(body["model"], "claude-sonnet-5-5")
        self.assertEqual(body["messages"][0]["role"], "user")

        t = FauxTransport(REPONSES["openai"])
        get_engine("openai", cle_api=CLE, modele="gpt-x", transport=t).reply(CTX, HISTO)
        url, headers, body = t.appels[0]
        self.assertEqual(headers["Authorization"], f"Bearer {CLE}")
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertEqual(body["model"], "gpt-x")

        t = FauxTransport(REPONSES["gemini"])
        get_engine("gemini", cle_api=CLE, modele="gemini-test", transport=t).reply(CTX, HISTO)
        url, headers, body = t.appels[0]
        self.assertIn("/models/gemini-test:generateContent", url)
        self.assertEqual(headers["x-goog-api-key"], CLE)
        self.assertEqual(body["contents"][0]["role"], "user")

    def test_historique_commence_par_user(self):
        msgs = get_engine("claude", cle_api=CLE).messages([Turn("interlocuteur", "Bonjour."), *HISTO])
        self.assertEqual([m["role"] for m in msgs], ["user", "assistant", "user"])

    def test_erreurs_neutres_sans_fuite_de_cle(self):
        cas = [TransportError(401), TransportError(429), TransportError(None),
               RuntimeError(f"boom {CLE}"), None]
        for erreur in cas:
            for nom in ("claude", "openai", "gemini"):
                with self.subTest(erreur=erreur, moteur=nom):
                    t = FauxTransport({"inattendu": True}, erreur)
                    moteur = get_engine(nom, cle_api=CLE, transport=t)
                    with self.assertRaises(EngineError) as ctx:
                        moteur.reply(CTX, HISTO)
                    self.assertNotIn(CLE, ctx.exception.message)
                    self.assertNotIn(CLE, str(ctx.exception))
                    self.assertEqual(ctx.exception.bascule, "simulation")
                    self.assertIsNone(ctx.exception.__cause__)
                    self.assertNotIn(CLE, repr(moteur))

    def test_transport_refuse_http_clair(self):
        with self.assertRaises(TransportError):
            transport_urllib("http://exemple.invalid", {}, {})


if __name__ == "__main__":
    unittest.main()
