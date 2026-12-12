"""Garde-fou de périmètre (ENF-01, CA-5)."""
import os
import unittest
from unittest import mock

from oral_trainer import config
from oral_trainer.config import DEFAULT_DB_PATH, MEMORY, PROJECT_ROOT, resolve_db_path


class ResolveDbPathTest(unittest.TestCase):
    def test_memoire_acceptee(self):
        self.assertEqual(resolve_db_path(":memory:"), MEMORY)

    def test_defaut_sous_data(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(config.ENV_DB, None)
            self.assertEqual(resolve_db_path(), DEFAULT_DB_PATH.resolve())
        self.assertEqual(DEFAULT_DB_PATH, PROJECT_ROOT / "data" / "oral_trainer.sqlite")

    def test_ca5_chemins_hors_projet_refuses(self):
        for chemin in ("/tmp/x.sqlite", "../x.sqlite", "data/../../x.sqlite", "/srv/fidia-brain/x.sqlite"):
            with self.subTest(chemin=chemin):
                with self.assertRaises(ValueError):
                    resolve_db_path(chemin)

    def test_racine_git_et_vide_refuses(self):
        for chemin in (str(PROJECT_ROOT), ".git/x.sqlite", "", "   "):
            with self.subTest(chemin=chemin):
                with self.assertRaises(ValueError):
                    resolve_db_path(chemin)

    def test_relatif_interprete_depuis_la_racine(self):
        self.assertEqual(resolve_db_path("data/a.sqlite"), (PROJECT_ROOT / "data" / "a.sqlite").resolve())

    def test_variable_environnement_controlee(self):
        with mock.patch.dict(os.environ, {config.ENV_DB: "/tmp/evil.sqlite"}):
            with self.assertRaises(ValueError):
                resolve_db_path()
        with mock.patch.dict(os.environ, {config.ENV_DB: ":memory:"}):
            self.assertEqual(resolve_db_path(), MEMORY)


if __name__ == "__main__":
    unittest.main()
