"""Garde-fous statiques du script de lancement (aucun démarrage réel : pas de port fixe en test)."""
import os
import subprocess
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SCRIPT = RACINE / "scripts" / "serveur.sh"


class ScriptServeurTest(unittest.TestCase):
    def setUp(self):
        self.texte = SCRIPT.read_text(encoding="utf-8")

    def test_syntaxe_bash_et_executable(self):
        subprocess.run(["bash", "-n", str(SCRIPT)], check=True)
        self.assertTrue(os.access(SCRIPT, os.X_OK))

    def test_ecoute_locale_uniquement(self):
        self.assertIn('HOTE="127.0.0.1"', self.texte)
        self.assertNotIn("0.0.0.0", self.texte)
        self.assertIn('--host "$HOTE"', self.texte)
        self.assertIn('PORT="${PORT:-8765}"', self.texte)

    def test_detache_et_logs_dans_le_projet(self):
        self.assertIn("setsid nohup python3 -m oral_trainer.server", self.texte)
        self.assertIn("</dev/null", self.texte)
        self.assertIn('LOG="$RACINE/data/server.log"', self.texte)
        self.assertIn('PIDF="$RACINE/data/server.pid"', self.texte)
        self.assertNotIn("/tmp", self.texte)

    def test_commande_inconnue_refusee(self):
        r = subprocess.run(["bash", str(SCRIPT), "inconnue"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("usage", r.stderr)


if __name__ == "__main__":
    unittest.main()
