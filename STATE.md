# Oral Trainer — Communication, Négociation & Leadership — STATE (mémoire de reprise)

> Lu au début de CHAQUE cycle par l'agent (contexte frais) ; mis à jour à la fin de chaque tâche.
> Dernière mise à jour : 12/12/2026 — [Fidia Brain / Claude] tâche #8 (lancement détaché `scripts/serveur.sh`, relance immédiate du port, vérification locale du service).
>
> **État réel du service (12/12/2026 ~15:40)** : actif sur `127.0.0.1:8765` (écoute locale uniquement), lancé par
> `scripts/serveur.sh start` (setsid + nohup, PID dans `data/server.pid`, logs dans `data/server.log`).
> ⚠️ Il tourne dans le cgroup du worker d'agent (`system.slice/brain-worker-….service`) : il survit aux commandes et
> aux fins de session shell, **mais pas à l'arrêt de ce service systemd**. Contrôler avec `scripts/serveur.sh status`,
> relancer avec `scripts/serveur.sh start`. Persistance réelle = supervision systemd (hors périmètre, voir parking lot).

## 1. Prochaine étape exacte
**Recette navigateur réelle + Lot D** : d'abord `scripts/serveur.sh status` (si inactif : `scripts/serveur.sh start`) ; ouvrir l'app via le reverse-proxy (`https://<hôte>/oral/`, avec la barre
oblique finale) et en direct (`http://127.0.0.1:8765/`), vérifier dans l'onglet Réseau que CSS/JS/favicon et `/api/…`
partent bien sous `/oral/`, puis dérouler le parcours complet dans Chrome (micro `fr-FR`, TTS, alerte 80 %, repli texte) et Firefox (repli texte), corriger les
écarts d'UI constatés (dont la nouvelle carte « Axes d'amélioration concrets » de la phase 4) ; puis enrichir `oral_trainer/engines/local.py` (banque de répliques module × profil × tour,
sans modifier `planifier_tactique`) avec tests dans `tests/test_engines.py`.

### Plan de travail
- [x] Vision, posture, stack et parcours 5 phases dans `PROJECT.md` (vérifié : relu, cohérent avec le référentiel)
- [x] Référentiel pédagogique `REFERENTIEL_PEDAGOGIQUE.md` (vérifié par `tests/test_specifications.py` : 6 modules, 8 profils, 5 critères)
- [x] Architecture technique `docs/ARCHITECTURE.md` (vérifié par tests)
- [x] Cahier des charges détaillé `docs/CAHIER_DES_CHARGES.md` : 5 phases, onboarding adaptatif, grille /20, stockage isolé (vérifié par tests)
- [x] Lot A — Socle : config (garde-fou périmètre), référentiel (parseur), storage (schéma SQLite) (vérifié : `test_config`, `test_referentiel`, `test_storage`)
- [x] Socle API & sessions (partie du Lot F) : `sessions.py` (jeton, TTL glissant, clé masquée) + `server.py` (health, référentiel, moteurs, session, apprenants/progression, séances, tours, abandon) (vérifié : `test_sessions`, `test_server` sur port éphémère)
- [x] Connecteurs multi-IA (Lot H) : `engines/` Claude/OpenAI/Gemini via transport injectable + moteur local minimal + erreurs neutres/bascule (vérifié : `test_engines`, CA-6 dans `test_server`)
- [x] Lot B — Analyse & notation : `analyse.py`, `scoring.py` + débrief local (3 reformulations, priorité unique) (vérifié : `test_analyse`, `test_scoring` — CA-2, CA-3, CA-4)
- [x] Lot C — Onboarding & cadrage : `onboarding.py` (table 3.2, Q2bis, profils pertinents en tête), `cadrage.py` (shu/ha/ri, m3/m6) (vérifié : `test_onboarding` — CA-8, `test_cadrage`)
- [x] Lot D (partiel) — `simulation.py` : durées 5.1, alerte 80 %, tours max, ouverture déterministe, fin suggérée (vérifié : `test_cadrage.SimulationTest`)
- [x] Service derrière préfixe reverse-proxy (`/oral/`, Caddy retire le préfixe) : liens relatifs `static/…` dans `index.html`, `urlApi()` (résolution via `document.baseURI`) dans `app.js`, `server.py` sert `/`, `/static/<f>` et `/<f>` avec garde-fous conservés (vérifié : `test_web.ServiceStatiqueTest`, `test_server.test_statique_anti_traversee`, curl sur 127.0.0.1:8765 ; **pas encore vérifié via Caddy dans un navigateur**)
- [x] Exploitation locale : `scripts/serveur.sh {start|stop|restart|status}` (127.0.0.1 forcé, détaché, PID/logs sous `data/`) + `allow_reuse_address = True` (relance immédiate malgré TIME_WAIT, pas de double écouteur) (vérifié : `test_script_serveur`, `test_server.RelanceServeurTest` qui échoue avec l'ancien réglage, 3 `restart` successifs avec trafic, curl : `/`, `/styles.css`, `/app.js`, `/favicon.svg`, `/api/health` → 200 ; `/.git/config`, `/../STATE.md`, `/PROJECT.md` → 404 ; **non persistant au-delà du worker**)
- [ ] Lot D (reste) — enrichir la banque de `engines/local.py` (module × profil × tour)
- [x] Lot E — Ancrage & progression Shu-Ha-Ri : `ancrage.py` (EF-50…54) (vérifié : `test_ancrage` — CA-7, et via API dans `test_parcours`)
- [x] Lot F — API HTTP : `GET /api/onboarding/questions`, `POST /api/onboarding`, `GET …/cadrage`, `POST …/demarrer`, `POST|GET …/evaluation` (409), `GET|POST …/ancrage`, tics en direct dans `/tours` (vérifié : `test_parcours` — CA-1)
- [x] Lot G — Frontend `web/` (index.html, styles.css, app.js : machine à états 5 phases, Web Speech API + repli texte, charte ardoise/#EA580C) (vérifié : `test_web` — CSP, routes, `node --check` ; **non recetté dans un vrai navigateur**)
- [x] Lot H (reste) — débrief qualitatif distant : `RemoteEngine.debrief` + `debrief.valider_distant` (3 reformulations validées par schéma JSON, repli local item par item, note inchangée — EF-42/44) (vérifié : `test_debrief`, faux transport)
- [x] Moteur de débriefing phase 4 (`debrief.py`) : axes d'amélioration concrets (constats chiffrés + verbatims, actions, exercice, indicateur mesurable, gain potentiel), points forts, affichage web (vérifié : `test_debrief` 19 tests, `node --check`)

## 2. Journal
- 12/12/2026 10:58 [Fidia Brain] Univers projet créé (`/srv/projects/oral-trainer`, branche `brain/oral-trainer`).
- 12/12/2026 [Claude] Tâche #3 : `docs/ARCHITECTURE.md` + `docs/CAHIER_DES_CHARGES.md` rédigés, `tests/test_specifications.py` ajouté, `data/` ignoré par git ; 14 tests OK.
- 12/12/2026 [Claude] Tâche #4 : socle backend stdlib (`oral_trainer/` : config, parametres, referentiel, storage, sessions, engines/, server) + 6 fichiers de tests ; 63 tests OK.
- 12/12/2026 [Claude] Tâche #5 : frontend `web/` 5 phases + `analyse`, `scoring`, `onboarding`, `cadrage`, `simulation`, `ancrage` + routes API ; 7 fichiers de tests ajoutés ; 110 tests OK.
- 12/12/2026 [Claude] Tâche #6 : moteur de débriefing `debrief.py` (axes d'amélioration concrets, débrief distant validé JSON + repli local), `RemoteEngine.debrief`, `prompt_debrief`, UI phase 4 ; `tests/test_debrief.py` ; 129 tests OK.
- 12/12/2026 [Claude] Tâche #7 : chargement des statiques et appels API sous préfixe `/oral/` (liens relatifs, `urlApi`, `_statique` accepte `/<fichier>` + refus des segments cachés) ; tests étendus ; 131 tests OK ; serveur relancé sur 127.0.0.1:8765 (log `data/server.log`).
- 12/12/2026 15:40 [Claude] Tâche #8 : `scripts/serveur.sh` (lancement détaché local), correctif `allow_reuse_address` (relance bloquée ~60 s par TIME_WAIT), 2 fichiers de tests ; 136 tests OK ; service actif sur 127.0.0.1:8765, contrôles curl OK ; persistance limitée au cgroup du worker.

## 3. Parking lot
- Graphique de progression par module sur l'écran bilan (skill dataviz) — après Lot G.
- Export PDF/Markdown d'un débrief de séance.
- Mode « enchaînement » : plusieurs modules dans une même séance.
- Mesure des silences pleins côté client à affiner (seuil 3 s, tolérance au bruit).
- Rattacher une séance à sa session/apprenant (aujourd'hui tout jeton valide peut poster sur n'importe quelle séance — acceptable en local mono-utilisateur).
- Confirmer les modèles par défaut OpenAI (`gpt-4.1-mini`) et Gemini (`gemini-2.5-flash`) (le sélecteur les affiche en placeholder).
- Envoyer au serveur le nombre de silences pleins mesurés côté client (aujourd'hui affiché seulement) pour l'intégrer au critère vocal.
- Phase 3 : permettre un tour « silence volontaire » (réponse au silence tactique sans texte).
- Reprise de séance après rechargement de page (jeton en mémoire seulement → la session est perdue au F5).
- Débrief distant : tester en conditions réelles (vraies clés) le respect du format JSON par Claude/OpenAI/Gemini ; envisager le mode JSON natif (`response_format` OpenAI, `responseMimeType` Gemini) pour réduire les rejets.
- Axes d'amélioration : suivre d'une séance à l'autre si l'indicateur mesurable de l'axe n°1 est atteint (historique par critère).
- Préfixe `/oral` sans barre finale : les liens relatifs se résolvent alors à la racine du domaine → ajouter côté Caddy `redir /oral /oral/ 308` (hors périmètre du projet) ou détecter le cas côté client.
- Lancer le serveur via un service supervisé plutôt qu'à la main — décision d'exploitation hors périmètre projet. Pas de bus systemd utilisateur disponible ; proposition pour l'opérateur : unité système `oral-trainer.service` avec `WorkingDirectory=/srv/projects/oral-trainer`, `ExecStart=/usr/bin/python3 -m oral_trainer.server --host 127.0.0.1 --port 8765`, `StandardOutput=append:/srv/projects/oral-trainer/data/server.log`, `StandardError=inherit`, `Restart=on-failure` (ou un `systemd-run --unit=oral-trainer …` ponctuel).
- `HEAD` renvoie 501 (non implémenté) : sans effet pour les navigateurs, mais à ajouter (`do_HEAD`) si Caddy ou une sonde de supervision l'utilise.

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

### Relais — tâche #5
- **Fait** : parcours web complet en 5 phases + briques backend nécessaires, tout en bibliothèque standard.
  Backend : `analyse.py` (béquilles du référentiel avec frontières de mots, négations directes, VAKOG + flexions, débit, ratio, questions ouvertes, concessions, précautions) ;
  `scoring.py` (heuristiques CDC §6.2 → 5 notes 0–4 + total, justification + verbatim par critère, 3 reformulations d'élite par gabarits, priorité unique, verdict) ;
  `onboarding.py` (Q1→Q4 + Q2bis, table 3.2, profils pertinents en tête, `ProfilSeance`, récapitulatif EF-13) ; `cadrage.py` (trame + exemple adapté à l'enjeu, 3 leviers, VAKOG, lexique, AMP, brief 60 s, contenu selon shu/ha/ri, ratio m3/m6, BATNA m6) ;
  `simulation.py` (durées 5.1, alerte 80 %, tours max, ouverture déterministe) ; `ancrage.py` (critère le plus faible, consignes 90 s, re-notation d'un seul critère, Shu-Ha-Ri EF-54).
  API (`server.py`) : `GET /api/onboarding/questions?q1=…`, `POST /api/onboarding` (crée la séance), `GET /api/seances/{id}/cadrage`, `POST …/demarrer` (ouverture idempotente), `/tours` renvoie `analyse.tics_tour/tics_cumul` + `fin_suggeree`, `POST|GET …/evaluation` (409 si déjà évaluée/abandonnée, niveau Shu-Ha-Ri recalculé), `GET|POST …/ancrage` (409 si déjà fait), progression avec recommandation.
  Frontend `web/` : accueil (pseudo, moteur, clé `password` effacée du DOM après envoi), diagnostic une question par écran avec retour arrière et récapitulatif, cadrage + chrono 60 s, simulation (chrono + alerte 80 %/fin, STT `fr-FR` interim, TTS désactivable, compteur de béquilles en direct, silences pleins ≥ 3 s, bascule EF-04 « Continuer en simulation locale »), débrief /20 (jauges, verbatims surlignés, tics, reformulations), ancrage 90 s (avant → après), bilan par module (niveau + barres de notes).
- **Fichiers touchés** : `oral_trainer/{analyse,scoring,onboarding,cadrage,simulation,ancrage}.py` (nouveaux), `oral_trainer/server.py`, `web/{index.html,styles.css,app.js,favicon.svg}` (nouveaux), `tests/test_{analyse,scoring,onboarding,cadrage,ancrage,parcours,web}.py` (nouveaux), `docs/ARCHITECTURE.md` (2 routes ajoutées au tableau §4.6), `STATE.md`.
- **Tests** : `python3 -m unittest discover -s tests` → `Ran 110 tests in ~1.8s — OK` (aucun réseau, bases `:memory:`, serveur `127.0.0.1` port 0 ; aucun `data/` créé).
- **Points d'attention** : l'UI n'a **pas** été recettée dans un vrai navigateur (pas de navigateur disponible) — seuls la syntaxe (`node --check`), la conformité CSP, l'existence des routes appelées et le service statique sont testés. CSP `default-src 'self'` : aucun script/style/gestionnaire inline dans le HTML (les largeurs des jauges passent par `el.style`, autorisé). `test_web` interdit `innerHTML`, `localStorage`, `sessionStorage`, `eval(` dans `app.js` (même en commentaire). La progression Shu-Ha-Ri est mise à jour **en phase 4** (pas en phase 5, facultative) ; l'évaluation d'ancrage stocke les 5 notes de la simulation avec le critère ciblé remplacé. La réplique d'ouverture est un tour `interlocuteur` (tactique `ouverture`) : elle compte dans le ratio de parole. Les heuristiques sont des marqueurs lexicaux (`scoring.MARQUEURS_TRAME`, `analyse.VAKOG_FLEXIONS`) : à affiner avec de vraies transcriptions. Pas de débrief distant (Lot H reste) : `debrief.source = "local"`.
- **Prochaine étape exacte** : recette navigateur réelle (Chrome + Firefox) du parcours via `python3 -m oral_trainer.server --port 8765 --db :memory:` puis enrichissement de la banque du moteur local (Lot D reste), comme décrit en §1.

### Relais — tâche #6
- **Fait** : moteur de débriefing et d'évaluation structurée /20 avec axes d'amélioration concrets.
  `oral_trainer/debrief.py` : `construire_debrief(seance, tours, ref, moteur)` → (Scorecard, débrief JSON) = `scoring.noter` (note, EF-44) + `scoring.debrief` (verdict, priorité, tics, 3 reformulations locales) + `axes_amelioration` (≤ 3 axes, critères < 4 triés note puis ordre de grille ; axe 1 = priorité unique ; chacun : constats chiffrés avec verbatims, actions concrètes, exercice = `ancrage.CONSIGNES`, indicateur mesurable, `gain_potentiel`) + `points_forts` (critères à 4/4) + `etapes_manquantes` de la trame + ripostes par tactique adverse (`RIPOSTES`).
  Débrief distant (Lot H) : `RemoteEngine.debrief()` (prompt `prompts.prompt_debrief` : notes fixées fournies, sortie JSON stricte, 1200 tokens) → `valider_distant()` (exactement 3 reformulations ; original cité mot pour mot ; reformulation sans béquille, mot proscrit ni négation ; champs ≤ 400 car. ; item invalide → item local de même rang ; structure invalide / `EngineError` → débrief local + champ `repli` ; clés `total`/`notes` ignorées). `debrief.source` = nom du moteur si enrichi, sinon `local`.
  Serveur : `POST /api/seances/{id}/evaluation` utilise `construire_debrief` avec le moteur de la session si l'en-tête `X-Session` est présent (facultatif ; sans session → local). Adaptateurs Claude/OpenAI/Gemini : `requete(..., max_tokens=400)`.
  Web : carte « Axes d'amélioration concrets » (constats, actions, exercice, objectif mesurable, points forts), synthèse/commentaires distants et message de repli.
- **Fichiers touchés** : `oral_trainer/debrief.py` (nouveau), `oral_trainer/engines/{remote,prompts,claude,openai,gemini}.py`, `oral_trainer/server.py`, `web/app.js`, `web/styles.css`, `docs/ARCHITECTURE.md` (arborescence, §4.3, tableau des tests), `tests/test_debrief.py` (nouveau, 19 tests), `STATE.md`.
- **Tests** : `python3 -m unittest discover -s tests` → `Ran 129 tests in ~1.4s — OK` (aucun réseau : faux transports ; bases `:memory:` ; serveur `127.0.0.1` port 0) ; `node --check web/app.js` OK.
- **Points d'attention** : aucun appel réel aux API distantes (format JSON à valider avec de vraies clés ; un LLM qui paraphrase le verbatim au lieu de le citer verra ses items rejetés → repli local). La validation des verbatims compare des textes normalisés (`analyse.normaliser`) en sous-chaîne. Le débrief distant ajoute un appel réseau (timeout 30 s) au moment de l'évaluation, en synchrone. L'UI n'est toujours pas recettée dans un vrai navigateur. Les évaluations antérieures persistées n'ont pas de champ `axes` : le front tolère son absence (`d.axes || []`).
- **Prochaine étape exacte** : recette navigateur réelle (Chrome + Firefox) du parcours via `python3 -m oral_trainer.server --port 8765 --db :memory:` (vérifier l'affichage de la carte « Axes d'amélioration concrets »), puis enrichir la banque de `oral_trainer/engines/local.py` (Lot D reste) avec tests dans `tests/test_engines.py`.

### Relais — tâche #7
- **Fait** : l'app fonctionne derrière un reverse-proxy à préfixe (Caddy `/oral/` retiré → `127.0.0.1:8765`).
  `web/index.html` : `href/src` relatifs (`static/favicon.svg`, `static/styles.css`, `static/app.js`) au lieu de `/static/…`.
  `web/app.js` : `urlApi(chemin)` résout `"/api/…"` relativement à `document.baseURI` (`/oral/` + `api/…`) ; seul `fetch` du fichier, dans `api()`. Les appels gardent la forme `api("GET", "/api/…")` (le test de correspondance des routes en dépend).
  `oral_trainer/server.py` `_statique` : accepte `/` → index, `/static/<f>`, `/static/` → index, et `/<f>` (ex. `/styles.css`, `/app.js`) ; conserve résolution sous `web_dir`, liste blanche d'extensions, en-têtes CSP/nosniff ; refuse en plus tout segment commençant par `.` et l'octet nul.
- **Fichiers touchés** : `oral_trainer/server.py`, `web/index.html`, `web/app.js`, `tests/test_web.py`, `tests/test_server.py`, `STATE.md`.
- **Tests** : `python3 -m unittest discover -s tests` → `Ran 131 tests … OK`. Nouveaux : `ServiceStatiqueTest.test_ressources_sans_prefixe_static` (200 + type + CSP + nosniff + contenu identique pour `/styles.css`, `/app.js`, `/favicon.svg`, `/index.html`, `/static/`), `FichiersWebTest.test_appels_api_relatifs_au_document` ; anti-traversée étendue (`/../STATE.md`, `/%2e%2e/…`, `/..%2fSTATE.md`, `/.git/config`, `/static/.hidden.js`, `/app.js%00.css`, `/oral_trainer/server.py`). Curl manuel sur le serveur relancé : statiques 200, `/PROJECT.md`, `/../STATE.md`, `/.git/config` → 404.
- **Points d'attention** : il faut accéder à `/oral/` **avec** la barre finale (sinon `static/…` se résout à la racine du domaine) — à régler côté Caddy, hors périmètre. Le serveur précédent (lancé à la main, log `/var/log/oral-trainer.log`) a été arrêté ; le nouveau écrit dans `data/server.log` (pour ne pas écrire hors périmètre) et a été lancé depuis une session d'agent : il peut s'arrêter avec elle → le relancer au besoin avec `cd /srv/projects/oral-trainer && nohup python3 -m oral_trainer.server --host 127.0.0.1 --port 8765 >> data/server.log 2>&1 &`. Après un arrêt, le port peut rester bloqué environ 60 s (TIME-WAIT).
- **Prochaine étape exacte** : recette navigateur via `/oral/` (voir §1).

### Relais — tâche #8
- **Fait** : lancement détaché reproductible + vérification locale du service derrière `/oral/`.
  `scripts/serveur.sh {start|stop|restart|status}` : hôte forcé `127.0.0.1`, `PORT` (défaut 8765), `setsid nohup … </dev/null`, PID `data/server.pid`, logs `data/server.log`, attente de `/api/health` au démarrage, attente de la fin du processus à l'arrêt.
  `oral_trainer/server.py` : `allow_reuse_address = True` (était `False` → toute relance échouait en `EADDRINUSE` pendant ~60 s à cause des connexions en TIME_WAIT côté serveur ; sous Linux, SO_REUSEADDR n'autorise pas deux écouteurs actifs).
  Front revérifié sans modification : `index.html` en `static/…` relatif, tous les appels via `api()` → `urlApi()` (`document.baseURI`), déjà couvert par `test_web`.
- **Fichiers touchés** : `scripts/serveur.sh` (nouveau, exécutable), `oral_trainer/server.py`, `tests/test_script_serveur.py` (nouveau), `tests/test_server.py` (`RelanceServeurTest`), `STATE.md`.
- **Tests** : `python3 -m unittest discover -s tests` → `Ran 136 tests … OK`. `RelanceServeurTest` vérifié en échec avec `allow_reuse_address = False`. Manuel : 3 `restart` successifs avec trafic OK ; curl `/`, `/styles.css`, `/app.js`, `/favicon.svg`, `/api/health` → 200 (CSP + nosniff présents) ; `/.git/config`, `/../STATE.md`, `/PROJECT.md` → 404 ; `ss` : écoute uniquement sur `127.0.0.1:8765`.
- **Points d'attention** : le processus a PPID 1 et sa propre session mais reste dans le cgroup `system.slice/brain-worker-….service` : **il sera tué quand ce worker s'arrêtera** (KillMode systemd). En sortir exige `systemd-run`/une unité système ou une écriture dans `/sys/fs/cgroup`, hors périmètre → non fait. La transition vers `allow_reuse_address = True` a été bloquée une fois par des TIME_WAIT hérités de l'instance lancée avec l'ancien code (le noyau exige SO_REUSEADDR des deux côtés) ; désormais réglé. `HEAD` → 501. Accès Caddy à `/oral/` non testé (pas de navigateur, config Caddy hors périmètre).
- **Prochaine étape exacte** : vérifier `scripts/serveur.sh status` (relancer avec `start` si inactif), puis recette navigateur via `/oral/` et Lot D (voir §1).

## Relais inter-moteurs (tenu par le runner — ne pas effacer les marqueurs)
<!-- brain:relais:debut -->
- **12/12/2026 11:31** · tâche #6 « Implémenter le moteur de débriefing et d'évaluation structurée sur 20 avec axes d'amélioration concrets » · moteur **claude** · essai 1 · 4 min 46 s · **VALIDÉE**
  - Fichiers touchés : STATE.md, docs/ARCHITECTURE.md, oral_trainer/debrief.py, oral_trainer/engines/claude.py, oral_trainer/engines/gemini.py, oral_trainer/engines/openai.py, oral_trainer/engines/prompts.py, oral_trainer/engines/remote.py, oral_trainer/server.py, tests/test_debrief.py, web/app.js, web/styles.css
  - Vérification : `python3 -m unittest discover -s tests` OK
- **12/12/2026 11:26** · tâche #5 « Développer l'interface web d'onboarding adaptatif et le parcours d'entraînement vocal en 5 phases » · moteur **claude** · essai 1 · 12 min 30 s · **VALIDÉE**
  - Fichiers touchés : STATE.md, docs/ARCHITECTURE.md, oral_trainer/analyse.py, oral_trainer/ancrage.py, oral_trainer/cadrage.py, oral_trainer/onboarding.py, oral_trainer/scoring.py, oral_trainer/server.py, oral_trainer/simulation.py, tests/test_analyse.py, tests/test_ancrage.py, tests/test_cadrage.py, tests/test_onboarding.py, tests/test_parcours.py, tests/test_scoring.py, tests/test_web.py, web/app.js, web/favicon.svg, web/index.html, web/styles.css
  - Vérification : `python3 -m unittest discover -s tests` OK
- **12/12/2026 11:14** · tâche #4 « Créer le socle backend Python (API FastAPI/Flask, gestion des sessions et des profils, connecteurs multi-IA) » · moteur **claude** · essai 1 · 7 min 53 s · **VALIDÉE**
  - Fichiers touchés : STATE.md, oral_trainer/__init__.py, oral_trainer/config.py, oral_trainer/engines/__init__.py, oral_trainer/engines/base.py, oral_trainer/engines/claude.py, oral_trainer/engines/gemini.py, oral_trainer/engines/local.py, oral_trainer/engines/openai.py, oral_trainer/engines/prompts.py, oral_trainer/engines/remote.py, oral_trainer/parametres.py, oral_trainer/referentiel.py, oral_trainer/server.py, oral_trainer/sessions.py, oral_trainer/storage.py, tests/test_config.py, tests/test_engines.py, tests/test_referentiel.py, tests/test_server.py, tests/test_sessions.py, tests/test_storage.py
  - Vérification : `python3 -m unittest discover -s tests` OK
- **12/12/2026 11:06** · tâche #3 « Rédiger l'architecture technique et le cahier des charges détaillé (5 phases, onboarding adaptatif, grille de notation s » · moteur **claude** · essai 1 · 3 min 33 s · **VALIDÉE**
  - Fichiers touchés : .gitignore, PROJECT.md, REFERENTIEL_PEDAGOGIQUE.md, STATE.md, docs/ARCHITECTURE.md, docs/CAHIER_DES_CHARGES.md, tests/test_specifications.py
  - Vérification : `python3 -m unittest discover -s tests` OK
<!-- brain:relais:fin -->
