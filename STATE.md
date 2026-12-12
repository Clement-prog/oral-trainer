# Oral Trainer — Communication, Négociation & Leadership — STATE (mémoire de reprise)

> Lu au début de CHAQUE cycle par l'agent (contexte frais) ; mis à jour à la fin de chaque tâche.
> Dernière mise à jour : 12/12/2026 — [Fidia Brain / Claude] tâche #3 (architecture + cahier des charges).

## 1. Prochaine étape exacte
Implémenter le **Lot A — Socle** (`docs/CAHIER_DES_CHARGES.md` §10) : créer `oral_trainer/__init__.py`,
`oral_trainer/config.py` (`PROJECT_ROOT`, `DEFAULT_DB_PATH`, `resolve_db_path` refusant tout chemin hors projet, cf. CA-5),
`oral_trainer/referentiel.py` (parseur de `REFERENTIEL_PEDAGOGIQUE.md` → 6 modules, 8 profils, 5 critères, béquilles, substitutions)
et `oral_trainer/storage.py` (schéma SQL de `docs/ARCHITECTURE.md` §4.5), avec `tests/test_config.py`, `tests/test_referentiel.py`, `tests/test_storage.py` (bases `:memory:` uniquement).

### Plan de travail
- [x] Vision, posture, stack et parcours 5 phases dans `PROJECT.md` (vérifié : relu, cohérent avec le référentiel)
- [x] Référentiel pédagogique `REFERENTIEL_PEDAGOGIQUE.md` (vérifié par `tests/test_specifications.py` : 6 modules, 8 profils, 5 critères)
- [x] Architecture technique `docs/ARCHITECTURE.md` (vérifié par tests)
- [x] Cahier des charges détaillé `docs/CAHIER_DES_CHARGES.md` : 5 phases, onboarding adaptatif, grille /20, stockage isolé (vérifié par tests)
- [ ] Lot A — Socle : config (garde-fou périmètre), référentiel (parseur), storage (schéma SQLite)
- [ ] Lot B — Analyse & notation : `analyse.py`, `scoring.py` (CA-2, CA-3, CA-4)
- [ ] Lot C — Onboarding & cadrage : `onboarding.py` (table 3.2, Q2bis), `cadrage.py`
- [ ] Lot D — Simulation locale : `engines/local.py`, `simulation.py` (tactiques par pression)
- [ ] Lot E — Ancrage & progression Shu-Ha-Ri (CA-7)
- [ ] Lot F — API HTTP (`sessions.py`, `server.py`, tests sur port éphémère)
- [ ] Lot G — Frontend `web/` (Web Speech API + repli texte, charte ardoise/#EA580C)
- [ ] Lot H — Moteurs distants Claude/OpenAI/Gemini (faux transport en test, CA-6)

## 2. Journal
- 12/12/2026 10:58 [Fidia Brain] Univers projet créé (`/srv/projects/oral-trainer`, branche `brain/oral-trainer`).
- 12/12/2026 [Claude] Tâche #3 : `docs/ARCHITECTURE.md` + `docs/CAHIER_DES_CHARGES.md` rédigés, `tests/test_specifications.py` ajouté, `data/` ignoré par git ; 14 tests OK.

## 3. Parking lot
- Graphique de progression par module sur l'écran bilan (skill dataviz) — après Lot G.
- Export PDF/Markdown d'un débrief de séance.
- Mode « enchaînement » : plusieurs modules dans une même séance.
- Mesure des silences pleins côté client à affiner (seuil 3 s, tolérance au bruit).

### Relais — tâche #3
- **Fait** : architecture technique (`docs/ARCHITECTURE.md` : principes, arborescence cible, couches, composants, schéma SQLite complet, API REST par phase, moteurs IA avec interface injectable, sécurité, stratégie de tests) et cahier des charges (`docs/CAHIER_DES_CHARGES.md` : EF-01…55, ENF-01…09, onboarding adaptatif Q1–Q4 + Q2bis avec table de décision Q1 → module/trame/profil/pression, tactiques par pression, grille /20 avec descripteurs 0–4 et heuristiques déterministes, règles Shu-Ha-Ri, CA-1…8, lots A–H). Travail en cours précédent (`PROJECT.md` réécrit, `REFERENTIEL_PEDAGOGIQUE.md`) conservé tel quel ; ajout d'une section 4 « Documents de référence » dans `PROJECT.md`.
- **Fichiers touchés** : `docs/ARCHITECTURE.md` (nouveau), `docs/CAHIER_DES_CHARGES.md` (nouveau), `tests/test_specifications.py` (nouveau), `PROJECT.md` (§4 ajoutée), `.gitignore` (`data/`), `STATE.md`.
- **Tests** : `python3 -m unittest discover -s tests` → `Ran 14 tests … OK`.
- **Points d'attention** : FastAPI **non installé** → choix acté de la bibliothèque standard (`http.server`, `sqlite3`, `urllib`) ; ne rien installer. Les tests ne doivent jamais écrire hors projet (pas de `tempfile` dans `/tmp`) → bases `:memory:`. `tests/test_specifications.py` vérifie des chaînes précises des docs (titres « ## N. Phase N — », tableau 6.1, table 3.2, « **Shu → Ha** »…) : si vous modifiez ces docs, adaptez le test. La note /20 doit toujours venir de `scoring.py` (le LLM ne fait que le qualitatif).
- **Prochaine étape exacte** : implémenter le Lot A (config + référentiel + storage + 3 fichiers de tests) comme décrit en §1 ci-dessus.

## Relais inter-moteurs (tenu par le runner — ne pas effacer les marqueurs)
<!-- brain:relais:debut -->
- **12/12/2026 11:06** · tâche #3 « Rédiger l'architecture technique et le cahier des charges détaillé (5 phases, onboarding adaptatif, grille de notation s » · moteur **claude** · essai 1 · 3 min 33 s · **VALIDÉE**
  - Fichiers touchés : .gitignore, PROJECT.md, REFERENTIEL_PEDAGOGIQUE.md, STATE.md, docs/ARCHITECTURE.md, docs/CAHIER_DES_CHARGES.md, tests/test_specifications.py
  - Vérification : `python3 -m unittest discover -s tests` OK
<!-- brain:relais:fin -->
