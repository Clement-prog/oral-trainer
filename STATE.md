# Oral Trainer — Communication, Négociation & Leadership — STATE (mémoire de reprise)

> Lu au début de CHAQUE cycle par l'agent (contexte frais) ; mis à jour à la fin de chaque tâche.
> Dernière mise à jour : 12/12/2026 — [Fidia Brain / Claude] tâche #4 (socle backend : config, référentiel, stockage, sessions, API, connecteurs multi-IA).

## 1. Prochaine étape exacte
Implémenter le **Lot B — Analyse & notation** (`docs/CAHIER_DES_CHARGES.md` §6.1–6.2) : créer
`oral_trainer/analyse.py` (comptage béquilles depuis `charger_referentiel().bequilles` avec frontières de mots,
négations directes, mots VAKOG, débit si `duree_ms`, ratio de parole) et `oral_trainer/scoring.py`
(5 notes 0–4 + total /20 via les heuristiques §6.2), avec `tests/test_analyse.py` et `tests/test_scoring.py`
couvrant CA-2 (phrase étalon → 4 tics, `vocal ≤ 1`), CA-3 (≥ 16/20) et CA-4 (`Storage.enregistrer_evaluation`).

### Plan de travail
- [x] Vision, posture, stack et parcours 5 phases dans `PROJECT.md` (vérifié : relu, cohérent avec le référentiel)
- [x] Référentiel pédagogique `REFERENTIEL_PEDAGOGIQUE.md` (vérifié par `tests/test_specifications.py` : 6 modules, 8 profils, 5 critères)
- [x] Architecture technique `docs/ARCHITECTURE.md` (vérifié par tests)
- [x] Cahier des charges détaillé `docs/CAHIER_DES_CHARGES.md` : 5 phases, onboarding adaptatif, grille /20, stockage isolé (vérifié par tests)
- [x] Lot A — Socle : config (garde-fou périmètre), référentiel (parseur), storage (schéma SQLite) (vérifié : `test_config`, `test_referentiel`, `test_storage`)
- [x] Socle API & sessions (partie du Lot F) : `sessions.py` (jeton, TTL glissant, clé masquée) + `server.py` (health, référentiel, moteurs, session, apprenants/progression, séances, tours, abandon) (vérifié : `test_sessions`, `test_server` sur port éphémère)
- [x] Connecteurs multi-IA (Lot H) : `engines/` Claude/OpenAI/Gemini via transport injectable + moteur local minimal + erreurs neutres/bascule (vérifié : `test_engines`, CA-6 dans `test_server`)
- [ ] Lot B — Analyse & notation : `analyse.py`, `scoring.py` (CA-2, CA-3, CA-4)
- [ ] Lot C — Onboarding & cadrage : `onboarding.py` (table 3.2, Q2bis), `cadrage.py`
- [ ] Lot D — Simulation locale : enrichir `engines/local.py` (banque module × profil × tour), `simulation.py` (durées 5.1, fin de séance)
- [ ] Lot E — Ancrage & progression Shu-Ha-Ri (CA-7)
- [ ] Lot F — API HTTP : routes restantes onboarding / cadrage / évaluation (409) / ancrage (le socle existe)
- [ ] Lot G — Frontend `web/` (Web Speech API + repli texte, charte ardoise/#EA580C)
- [ ] Lot H (reste) — débrief qualitatif distant (3 reformulations validées par schéma JSON, repli local)

## 2. Journal
- 12/12/2026 10:58 [Fidia Brain] Univers projet créé (`/srv/projects/oral-trainer`, branche `brain/oral-trainer`).
- 12/12/2026 [Claude] Tâche #3 : `docs/ARCHITECTURE.md` + `docs/CAHIER_DES_CHARGES.md` rédigés, `tests/test_specifications.py` ajouté, `data/` ignoré par git ; 14 tests OK.
- 12/12/2026 [Claude] Tâche #4 : socle backend stdlib (`oral_trainer/` : config, parametres, referentiel, storage, sessions, engines/, server) + 6 fichiers de tests ; 63 tests OK.

## 3. Parking lot
- Graphique de progression par module sur l'écran bilan (skill dataviz) — après Lot G.
- Export PDF/Markdown d'un débrief de séance.
- Mode « enchaînement » : plusieurs modules dans une même séance.
- Mesure des silences pleins côté client à affiner (seuil 3 s, tolérance au bruit).
- Rattacher une séance à sa session/apprenant (aujourd'hui tout jeton valide peut poster sur n'importe quelle séance — acceptable en local mono-utilisateur).
- Confirmer les modèles par défaut OpenAI (`gpt-4.1-mini`) et Gemini (`gemini-2.5-flash`) au moment du Lot G (sélecteur).

### Relais — tâche #3
- **Fait** : architecture technique (`docs/ARCHITECTURE.md` : principes, arborescence cible, couches, composants, schéma SQLite complet, API REST par phase, moteurs IA avec interface injectable, sécurité, stratégie de tests) et cahier des charges (`docs/CAHIER_DES_CHARGES.md` : EF-01…55, ENF-01…09, onboarding adaptatif Q1–Q4 + Q2bis avec table de décision Q1 → module/trame/profil/pression, tactiques par pression, grille /20 avec descripteurs 0–4 et heuristiques déterministes, règles Shu-Ha-Ri, CA-1…8, lots A–H). Travail en cours précédent (`PROJECT.md` réécrit, `REFERENTIEL_PEDAGOGIQUE.md`) conservé tel quel ; ajout d'une section 4 « Documents de référence » dans `PROJECT.md`.
- **Fichiers touchés** : `docs/ARCHITECTURE.md` (nouveau), `docs/CAHIER_DES_CHARGES.md` (nouveau), `tests/test_specifications.py` (nouveau), `PROJECT.md` (§4 ajoutée), `.gitignore` (`data/`), `STATE.md`.
- **Tests** : `python3 -m unittest discover -s tests` → `Ran 14 tests … OK`.
- **Points d'attention** : FastAPI **non installé** → choix acté de la bibliothèque standard (`http.server`, `sqlite3`, `urllib`) ; ne rien installer. Les tests ne doivent jamais écrire hors projet (pas de `tempfile` dans `/tmp`) → bases `:memory:`. `tests/test_specifications.py` vérifie des chaînes précises des docs (titres « ## N. Phase N — », tableau 6.1, table 3.2, « **Shu → Ha** »…) : si vous modifiez ces docs, adaptez le test. La note /20 doit toujours venir de `scoring.py` (le LLM ne fait que le qualitatif).
- **Prochaine étape exacte** : implémenter le Lot A (config + référentiel + storage + 3 fichiers de tests) comme décrit en §1 ci-dessus.

### Relais — tâche #4
- **Fait** : socle backend en bibliothèque standard (FastAPI absent → `http.server`, conformément à `docs/ARCHITECTURE.md` P2). Paquet `oral_trainer/` :
  `config.py` (`PROJECT_ROOT`, `DEFAULT_DB_PATH`, `resolve_db_path` : refuse hors projet, `..`, racine, `.git`, env `ORAL_TRAINER_DB` contrôlée — CA-5) ;
  `referentiel.py` (parseur → 6 modules `m1…m6`, 8 profils `securitaire…manipulateur` avec leviers, 5 critères `clarte/vocal/impact/ecoute/posture`, 10 trames dont `bluf`, `poe`, `pitch`, `samba`, béquilles, 3 substitutions, VAKOG, Shu-Ha-Ri ; `ReferentielError` si la forme change) ;
  `parametres.py` (pressions, défauts par module table 3.2, tactiques table 5.3, `planifier_tactique` déterministe partagé par tous les moteurs) ;
  `storage.py` (schéma §4.5 identique, `Storage` thread-safe, apprenants pseudonymes, séances, tours transactionnels, évaluations avec total recalculé = somme — CA-4, progression `shu` par défaut + upsert) ;
  `sessions.py` (jeton `token_urlsafe(32)`, TTL 2 h glissant, clé jamais dans repr/public/pickle) ;
  `engines/` (`base.py` interface `SimContext/Turn/Reply/EngineError`, `local.py` moteur sans clé déterministe minimal, `remote.py` transport urllib HTTPS injectable + erreurs neutres 401/429/réseau avec `bascule="simulation"`, `claude.py`, `openai.py`, `gemini.py` — clé en en-tête uniquement, `prompts.py` persona interlocuteur) ;
  `server.py` (routes `/api/health`, `/api/referentiel`, `/api/moteurs`, `POST|GET|DELETE /api/session`, `GET|POST /api/apprenants`, `/api/apprenants/{pseudo}[/progression]`, `POST /api/seances`, `GET /api/seances/{id}`, `POST /api/seances/{id}/tours`, `POST /api/seances/{id}/abandon` ; 64 Kio max, en-têtes CSP/nosniff, logs sans corps ni clé, statique `web/` anti-traversée ; `python3 -m oral_trainer.server --port 8765`).
- **Fichiers touchés** : `oral_trainer/` (nouveau : `__init__.py`, `config.py`, `parametres.py`, `referentiel.py`, `storage.py`, `sessions.py`, `server.py`, `engines/{__init__,base,prompts,local,remote,claude,openai,gemini}.py`), `tests/test_{config,referentiel,storage,sessions,engines,server}.py` (nouveaux), `STATE.md`.
- **Tests** : `python3 -m unittest discover -s tests` → `Ran 63 tests in 0.6s — OK` (aucun réseau : faux transport ; bases `:memory:` ; serveur sur `127.0.0.1` port 0 arrêté en fin de test ; vérifié qu'aucun `data/` ni fichier `/tmp` n'est créé).
- **Points d'attention** : aucun appel réel aux API Claude/OpenAI/Gemini n'a été testé (pas de clé, pas de réseau) — formats conformes à la doc publique mais à valider en conditions réelles. `engines/openai.py` est un module du paquet (import relatif), ne pas le confondre avec le SDK `openai` (non utilisé). Le moteur local est volontairement minimal (banque par tactique + style de profil) : le Lot D doit l'enrichir sans changer `planifier_tactique` (déterminisme). `POST /api/seances` accepte un profil explicite ; l'onboarding adaptatif (Lot C) devra produire ces champs puis appeler la même logique. Le comptage des béquilles n'est pas encore renvoyé par `/tours` (Lot B : `analyse.py`). Pas de débrief distant (`Engine.debrief`) : à ajouter avec le Lot B/H. Fallback EF-04 : le client recrée une session `simulation` et continue sur la même séance (testé).
- **Prochaine étape exacte** : implémenter le Lot B (`analyse.py` + `scoring.py` + `tests/test_analyse.py` + `tests/test_scoring.py`, CA-2/CA-3/CA-4) comme décrit en §1.

## Relais inter-moteurs (tenu par le runner — ne pas effacer les marqueurs)
<!-- brain:relais:debut -->
- **12/12/2026 11:14** · tâche #4 « Créer le socle backend Python (API FastAPI/Flask, gestion des sessions et des profils, connecteurs multi-IA) » · moteur **claude** · essai 1 · 7 min 53 s · **VALIDÉE**
  - Fichiers touchés : STATE.md, oral_trainer/__init__.py, oral_trainer/config.py, oral_trainer/engines/__init__.py, oral_trainer/engines/base.py, oral_trainer/engines/claude.py, oral_trainer/engines/gemini.py, oral_trainer/engines/local.py, oral_trainer/engines/openai.py, oral_trainer/engines/prompts.py, oral_trainer/engines/remote.py, oral_trainer/parametres.py, oral_trainer/referentiel.py, oral_trainer/server.py, oral_trainer/sessions.py, oral_trainer/storage.py, tests/test_config.py, tests/test_engines.py, tests/test_referentiel.py, tests/test_server.py, tests/test_sessions.py, tests/test_storage.py
  - Vérification : `python3 -m unittest discover -s tests` OK
- **12/12/2026 11:06** · tâche #3 « Rédiger l'architecture technique et le cahier des charges détaillé (5 phases, onboarding adaptatif, grille de notation s » · moteur **claude** · essai 1 · 3 min 33 s · **VALIDÉE**
  - Fichiers touchés : .gitignore, PROJECT.md, REFERENTIEL_PEDAGOGIQUE.md, STATE.md, docs/ARCHITECTURE.md, docs/CAHIER_DES_CHARGES.md, tests/test_specifications.py
  - Vérification : `python3 -m unittest discover -s tests` OK
<!-- brain:relais:fin -->
