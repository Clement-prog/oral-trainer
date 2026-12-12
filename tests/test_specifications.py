"""Tâche #3 : vérifie que l'architecture et le cahier des charges existent et restent
cohérents avec REFERENTIEL_PEDAGOGIQUE.md (6 modules, 8 profils, 5 critères /4, stockage isolé)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
REFERENTIEL = ROOT / "REFERENTIEL_PEDAGOGIQUE.md"
ARCHI = ROOT / "docs" / "ARCHITECTURE.md"
CDC = ROOT / "docs" / "CAHIER_DES_CHARGES.md"

PROFILS = (
    "Sécuritaire", "Économe/Rationnel", "Orgueilleux/Dominant", "Exclusif/Novateur",
    "Affectif/Relationnel", "Pragmatique", "Paranoïaque/Méfiant", "Manipulateur",
)
CRITERES = (
    "Clarté et architecture", "Maîtrise vocale et tempo", "Impact psychologique et cadrage",
    "Écoute et réactivité tactique", "Alignement et posture",
)
BEQUILLES = ("euh", "du coup", "en fait")
TRAMES = ("BLUF", "What/So What/Now What", "ADD", "CALM", "4 I", "AAA", "Position-Objectif-Enjeu")


def lire(chemin):
    return chemin.read_text(encoding="utf-8")


class ReferentielTest(unittest.TestCase):
    def test_referentiel_contient_6_modules_8_profils_5_criteres(self):
        texte = lire(REFERENTIEL)
        modules = re.findall(r"\*Module (\d) — ", texte)
        self.assertEqual(modules, ["1", "2", "3", "4", "5", "6"])
        for profil in PROFILS:
            self.assertIn(f"*{profil}*", texte, profil)
        for critere in CRITERES:
            self.assertIn(f"*{critere} (/4)*", texte, critere)


class ArchitectureTest(unittest.TestCase):
    def setUp(self):
        self.texte = lire(ARCHI)

    def test_stockage_isole_dans_le_projet(self):
        self.assertIn("data/oral_trainer.sqlite", self.texte)
        self.assertIn("resolve_db_path", self.texte)
        self.assertIn(":memory:", self.texte)

    def test_schema_sqlite_borne_les_notes(self):
        for colonne in ("clarte", "vocal", "impact", "ecoute", "posture"):
            self.assertRegex(self.texte, rf"{colonne}\s+INTEGER NOT NULL CHECK \({colonne} BETWEEN 0 AND 4\)")
        self.assertIn("CHECK (total BETWEEN 0 AND 20)", self.texte)
        self.assertIn("CHECK (niveau IN ('shu','ha','ri'))", self.texte)

    def test_moteurs_ia_et_secret_non_persiste(self):
        for moteur in ("simulation", "claude", "openai", "gemini"):
            self.assertIn(f"`{moteur}`", self.texte, moteur)
        self.assertIn("jamais en base", self.texte)

    def test_bibliotheque_standard_uniquement(self):
        self.assertIn("http.server", self.texte)
        self.assertIn("sqlite3", self.texte)

    def test_routes_couvrent_les_5_phases(self):
        lignes_api = [l for l in self.texte.splitlines() if "`/api/" in l]
        phases = {m for l in lignes_api for m in re.findall(r"\|\s*([1-5])\s*\|", l)}
        self.assertEqual(phases, {"1", "2", "3", "4", "5"})


class CahierDesChargesTest(unittest.TestCase):
    def setUp(self):
        self.texte = lire(CDC)

    def test_5_phases_presentes(self):
        for n in range(1, 6):
            self.assertRegex(self.texte, rf"## \d+\. Phase {n} — ")

    def test_onboarding_couvre_6_modules_et_8_profils(self):
        section = self.texte.split("## 3. Phase 1")[1].split("## 4. Phase 2")[0]
        self.assertEqual(sorted(set(re.findall(r"\| (m[1-6]) ", section))),
                         ["m1", "m2", "m3", "m4", "m5", "m6"])
        for profil in PROFILS:
            self.assertIn(profil, section, profil)
        for pression in ("Bienveillant", "Exigeant", "Confrontation"):
            self.assertIn(pression, section)
        self.assertIn("Q2bis", section)

    def test_grille_sur_20_avec_5_criteres_notes_de_0_a_4(self):
        section = self.texte.split("### 6.1")[1].split("### 6.2")[0]
        for critere in CRITERES:
            self.assertIn(critere, section, critere)
        notes = re.findall(r"^\| ([0-4]) \|", section, flags=re.MULTILINE)
        self.assertEqual(notes, ["4", "3", "2", "1", "0"])
        self.assertIn("/20", self.texte)

    def test_bequilles_trames_et_shu_ha_ri(self):
        for b in BEQUILLES:
            self.assertIn(f"`{b}`", self.texte, b)
        for trame in TRAMES:
            self.assertIn(trame.split("/")[0], self.texte, trame)
        for regle in ("niveau initial **Shu**", "**Shu → Ha**", "**Ha → Ri**", "Rétrogradation"):
            self.assertIn(regle, self.texte, regle)

    def test_stockage_isole_exige(self):
        self.assertIn("ENF-01", self.texte)
        self.assertIn("data/oral_trainer.sqlite", self.texte)

    def test_exemple_de_bequilles_coherent(self):
        """CA-2 : le comptage annoncé dans la recette correspond à la phrase étalon."""
        m = re.search(r"« (Euh, du coup[^»]+)»", self.texte)
        self.assertIsNotNone(m)
        phrase = m.group(1).lower()
        compte = {b: len(re.findall(rf"(?<!\w){re.escape(b)}(?!\w)", phrase)) for b in BEQUILLES}
        self.assertEqual(compte, {"euh": 2, "du coup": 1, "en fait": 1})


if __name__ == "__main__":
    unittest.main()
