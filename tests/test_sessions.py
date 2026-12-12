"""Sessions en mémoire : jeton, TTL glissant, clé jamais exposée (EF-03, P5)."""
import pickle
import unittest

from oral_trainer.sessions import SessionStore

CLE = "sk-test-SECRET-1234567890"


class Horloge:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class SessionsTest(unittest.TestCase):
    def setUp(self):
        self.h = Horloge()
        self.store = SessionStore(ttl_s=100, horloge=self.h)

    def test_creation_et_jeton_opaque(self):
        s = self.store.creer("claude", CLE, "claude-sonnet-5-5")
        self.assertGreaterEqual(len(s.jeton), 40)
        self.assertIs(self.store.obtenir(s.jeton), s)
        self.assertEqual(s.cle_api, CLE)
        self.assertNotEqual(s.jeton, self.store.creer("simulation").jeton)
        self.assertIsNone(self.store.obtenir("inconnu"))
        self.assertIsNone(self.store.obtenir(None))

    def test_cle_jamais_exposee(self):
        s = self.store.creer("openai", CLE)
        self.assertNotIn(CLE, repr(s))
        self.assertNotIn(CLE, str(s))
        self.assertNotIn(CLE, str(s.public()))
        self.assertTrue(s.public()["cle_fournie"])
        with self.assertRaises(TypeError):
            pickle.dumps(s)

    def test_ttl_glissant_et_purge(self):
        s = self.store.creer("simulation")
        self.h.t += 90
        self.assertIsNotNone(self.store.obtenir(s.jeton))  # rafraîchit
        self.h.t += 90
        self.assertIsNotNone(self.store.obtenir(s.jeton))
        self.h.t += 101
        self.assertIsNone(self.store.obtenir(s.jeton))
        self.assertEqual(len(self.store), 0)

    def test_suppression(self):
        s = self.store.creer("simulation")
        self.assertTrue(self.store.supprimer(s.jeton))
        self.assertFalse(self.store.supprimer(s.jeton))


if __name__ == "__main__":
    unittest.main()
