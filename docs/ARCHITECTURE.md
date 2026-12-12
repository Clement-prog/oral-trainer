# Oral Trainer — Architecture technique

> Document de référence technique. Source fonctionnelle : `docs/CAHIER_DES_CHARGES.md`.
> Source pédagogique (obligatoire) : `REFERENTIEL_PEDAGOGIQUE.md`. Vision : `PROJECT.md`.
> Rédigé le 12/12/2026 (tâche #3).

## 1. Principes directeurs

| # | Principe | Conséquence technique |
|---|----------|-----------------------|
| P1 | **Stockage isolé** : rien n'est écrit hors de `/srv/projects/oral-trainer` | Chemin SQLite résolu et vérifié sous la racine projet ; tests en base `:memory:` ; aucun fichier temporaire système |
| P2 | **Zéro dépendance système** | Bibliothèque standard Python 3.12 uniquement (`http.server`, `sqlite3`, `urllib.request`, `json`, `unittest`). FastAPI n'est **pas** installé sur le serveur → serveur standard propre |
| P3 | **Référentiel = source de vérité** | Modules, profils, trames, critères, béquilles et substitutions lexicales sont chargés depuis `REFERENTIEL_PEDAGOGIQUE.md` (parseur dédié), jamais dupliqués en dur ailleurs que dans un catalogue validé par test contre ce fichier |
| P4 | **Fonctionne sans clé** | Moteur `simulation` local déterministe toujours disponible ; moteurs Claude / OpenAI / Gemini optionnels |
| P5 | **Secrets jamais persistés** | Clé API conservée uniquement en mémoire de session serveur (TTL), jamais en base, jamais en log, jamais renvoyée au client |
| P6 | **Testabilité** | Logique métier pure (sans I/O) séparée du transport HTTP et de l'accès réseau ; les appels LLM passent par une interface injectable (faux transport en test) |

## 2. Arborescence cible

```
oral-trainer/
├── PROJECT.md · STATE.md · AGENTS.md · REFERENTIEL_PEDAGOGIQUE.md
├── docs/
│   ├── ARCHITECTURE.md            ← ce document
│   └── CAHIER_DES_CHARGES.md
├── oral_trainer/                  ← paquet Python (backend)
│   ├── __init__.py
│   ├── config.py                  ← racine projet, chemin DB, garde-fou de périmètre
│   ├── referentiel.py             ← parseur du référentiel + catalogue typé
│   ├── onboarding.py              ← Phase 1 : questions adaptatives → Profil de séance
│   ├── cadrage.py                 ← Phase 2 : trame recommandée, VAKOG, lexique, brief 60 s
│   ├── simulation.py              ← Phase 3 : moteur de tour de parole, relances tactiques
│   ├── analyse.py                 ← détection béquilles, négations, VAKOG, débit, ratio
│   ├── scoring.py                 ← Phase 4 : grille 5 × 4 = /20, reformulations d'élite
│   ├── debrief.py                 ← Phase 4 : orchestration du débrief, axes d'amélioration, validation JSON distante
│   ├── ancrage.py                 ← Phase 5 : micro-exercice 90 s, progression Shu-Ha-Ri
│   ├── storage.py                 ← SQLite (schéma, migrations, repositories)
│   ├── sessions.py                ← sessions HTTP en mémoire (jeton, TTL, clé API)
│   ├── engines/
│   │   ├── __init__.py            ← registre + fabrique `get_engine(nom)`
│   │   ├── base.py                ← interface `Engine`
│   │   ├── local.py               ← moteur « simulation » sans clé
│   │   ├── claude.py · openai.py · gemini.py   ← adaptateurs HTTP (urllib)
│   │   └── prompts.py             ← gabarits de prompts système (persona, coach)
│   └── server.py                  ← `http.server` : routes API + fichiers statiques
├── web/                           ← frontend autonome (aucun build)
│   ├── index.html
│   ├── styles.css                 ← ardoise/anthracite, accent #EA580C
│   └── app.js                     ← machine à états 5 phases, Web Speech API, repli texte
├── data/                          ← créé à l'exécution ; `oral_trainer.sqlite` (ignoré par git)
└── tests/                         ← unittest, un fichier par module métier
```

Lancement prévu : `python3 -m oral_trainer.server --port 8765` (port **non durable**, `127.0.0.1` par défaut, lancé à la demande uniquement).

## 3. Vue en couches

```
 Navigateur (web/app.js)
   │  Web Speech API : SpeechRecognition (STT fr-FR) + speechSynthesis (TTS)
   │  Repli : zone de saisie texte si STT indisponible ou refusé
   ▼  JSON / HTTP (fetch)
 server.py ── routes ──► sessions.py (jeton, clé API en RAM)
   │
   ├─► onboarding · cadrage · simulation · scoring · ancrage   (logique pure)
   │        │                 │
   │        ▼                 ▼
   │   referentiel.py     engines/ (local | claude | openai | gemini)
   │                          │ urllib (HTTPS sortant uniquement si clé fournie)
   └─► storage.py ──► data/oral_trainer.sqlite
```

Règle de dépendance : les modules métier ne connaissent ni HTTP ni SQLite ; `server.py` orchestre.

## 4. Composants

### 4.1 `config.py` — garde-fou de périmètre
- `PROJECT_ROOT = Path(__file__).resolve().parent.parent`.
- `DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "oral_trainer.sqlite"`.
- `resolve_db_path(valeur)` : accepte `":memory:"` ; sinon résout le chemin et lève `ValueError` s'il n'est pas **sous** `PROJECT_ROOT` (protection contre `..`, liens symboliques, chemins absolus externes). Variable d'environnement facultative `ORAL_TRAINER_DB` soumise au même contrôle.

### 4.2 `referentiel.py`
- Lit `REFERENTIEL_PEDAGOGIQUE.md` (UTF-8) et expose un objet `Referentiel` immuable :
  `modules` (6), `profils` (8), `trames` (6 + BLUF + Position-Objectif-Enjeu), `criteres` (5, barème 4), `bequilles` (`euh`, `du coup`, `en fait`), `substitutions` (interdit → recommandé), `vakog` (lexique par canal), `niveaux_shu_ha_ri`.
- Chaque entrée porte un identifiant stable (`m1`…`m6`, `securitaire`, `clarte`…) utilisé par l'API et la base.
- Test de cohérence : le parseur doit retrouver exactement 6 modules, 8 profils, 5 critères ; échec explicite si le référentiel change de forme.

### 4.3 Moteurs IA (`engines/`)
Interface commune :

```python
class Engine(Protocol):
    name: str                                   # "simulation" | "claude" | "openai" | "gemini"
    def reply(self, contexte: SimContext, historique: list[Turn]) -> str: ...      # réplique de l'interlocuteur
    def debrief(self, contexte: SimContext, historique: list[Turn], scores: Scorecard) -> Debrief: ...
```

| Moteur | Clé | Transport | Comportement |
|--------|-----|-----------|--------------|
| `simulation` | aucune | aucun | Répliques choisies dans une banque déterministe indexée (module × profil × pression × tour), relances tactiques du référentiel (interruption, miroir, silence, Columbo, objection prix, attaque rhétorique). Graine = id de séance → reproductible |
| `claude` | session | `POST https://api.anthropic.com/v1/messages` (en-têtes `x-api-key`, `anthropic-version`) | Modèle par défaut configurable (`claude-sonnet-5-5`) |
| `openai` | session | `POST https://api.openai.com/v1/chat/completions` | Modèle configurable |
| `gemini` | session | `POST https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent` | Modèle configurable |

- Les adaptateurs reçoivent un `transport` injectable (`callable(url, headers, body) -> dict`) : en test, un faux transport ; **aucun appel réseau dans la suite de tests**.
- Timeout 30 s ; en cas d'erreur (réseau, 401, quota) → réponse `502` côté API avec message neutre et **bascule proposée** sur `simulation` (jamais de fuite de la clé dans le message).
- **La notation /20 est toujours calculée par `scoring.py`** (déterministe, auditable). Le LLM n'enrichit que le texte qualitatif (verbatims commentés, 3 reformulations d'élite) ; si sa sortie est invalide, on retombe sur le débrief local. Implémentation : `RemoteEngine.debrief()` (JSON strict) → `debrief.valider_distant()` (3 reformulations, verbatim cité mot pour mot, sans béquille/mot proscrit/négation ; item invalide remplacé par l'item local, champs numériques ignorés).

### 4.4 `sessions.py`
- Jeton opaque `secrets.token_urlsafe(32)` remis au client (en-tête `X-Session`).
- Contenu en RAM : moteur choisi, clé API, modèle, id de séance courante, horodatage. TTL 2 h glissant, purge paresseuse.
- `__repr__` masque la clé (`sk-…abcd` → `****`). Aucune sérialisation de la clé.

### 4.5 `storage.py` — modèle de données SQLite

```sql
CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL);

CREATE TABLE IF NOT EXISTS apprenant (
  id            INTEGER PRIMARY KEY,
  pseudo        TEXT NOT NULL UNIQUE,          -- pseudonyme local, aucune donnée nominative
  cree_le       TEXT NOT NULL                  -- ISO 8601 UTC
);

CREATE TABLE IF NOT EXISTS seance (
  id            INTEGER PRIMARY KEY,
  apprenant_id  INTEGER NOT NULL REFERENCES apprenant(id),
  module_id     TEXT NOT NULL CHECK (module_id IN ('m1','m2','m3','m4','m5','m6')),
  profil_id     TEXT NOT NULL,
  pression      TEXT NOT NULL CHECK (pression IN ('bienveillant','exigeant','confrontation')),
  enjeu         TEXT NOT NULL,
  trame_id      TEXT NOT NULL,
  moteur        TEXT NOT NULL,
  niveau        TEXT NOT NULL CHECK (niveau IN ('shu','ha','ri')),
  debut         TEXT NOT NULL,
  fin           TEXT,
  statut        TEXT NOT NULL DEFAULT 'en_cours'   -- en_cours | evaluee | abandonnee
);

CREATE TABLE IF NOT EXISTS tour (
  id            INTEGER PRIMARY KEY,
  seance_id     INTEGER NOT NULL REFERENCES seance(id) ON DELETE CASCADE,
  rang          INTEGER NOT NULL,
  locuteur      TEXT NOT NULL CHECK (locuteur IN ('apprenant','interlocuteur')),
  texte         TEXT NOT NULL,
  duree_ms      INTEGER,                       -- NULL en saisie texte
  tactique      TEXT,                          -- relance utilisée par l'interlocuteur
  UNIQUE (seance_id, rang)
);

CREATE TABLE IF NOT EXISTS evaluation (
  id            INTEGER PRIMARY KEY,
  seance_id     INTEGER NOT NULL REFERENCES seance(id) ON DELETE CASCADE,
  type          TEXT NOT NULL CHECK (type IN ('simulation','ancrage')),
  clarte        INTEGER NOT NULL CHECK (clarte BETWEEN 0 AND 4),
  vocal         INTEGER NOT NULL CHECK (vocal BETWEEN 0 AND 4),
  impact        INTEGER NOT NULL CHECK (impact BETWEEN 0 AND 4),
  ecoute        INTEGER NOT NULL CHECK (ecoute BETWEEN 0 AND 4),
  posture       INTEGER NOT NULL CHECK (posture BETWEEN 0 AND 4),
  total         INTEGER NOT NULL CHECK (total BETWEEN 0 AND 20),
  tics_json     TEXT NOT NULL,                 -- {"euh": 3, "du coup": 1, "en fait": 0}
  debrief_json  TEXT NOT NULL,                 -- verbatims, justifications, 3 reformulations
  cree_le       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS progression (
  apprenant_id  INTEGER NOT NULL REFERENCES apprenant(id),
  module_id     TEXT NOT NULL,
  niveau        TEXT NOT NULL CHECK (niveau IN ('shu','ha','ri')),
  maj_le        TEXT NOT NULL,
  PRIMARY KEY (apprenant_id, module_id)
);
```

- `PRAGMA foreign_keys = ON`, `journal_mode = WAL` (fichiers `-wal`/`-shm` restent dans `data/`).
- Contrainte applicative : `total = clarte + vocal + impact + ecoute + posture` (vérifiée en Python **et** par test).
- Migrations idempotentes numérotées via `schema_version`.
- `data/` est créé paresseusement par `storage.connect()` après validation par `config.resolve_db_path`. Ajouter `data/` au `.gitignore`.

### 4.6 `server.py` — API HTTP (JSON, préfixe `/api`)

| Méthode | Route | Phase | Rôle |
|---------|-------|-------|------|
| GET | `/` , `/static/*` | — | Sert `web/` (liste blanche d'extensions, anti-traversée de chemin) |
| GET | `/api/health` | — | `{"status":"ok"}` |
| GET | `/api/referentiel` | — | Catalogue (modules, profils, trames, critères) |
| POST | `/api/session` | — | Crée une session `{moteur, cle_api?, modele?}` → `{jeton}` ; la clé n'est jamais renvoyée |
| GET | `/api/onboarding/questions` | 1 | Question suivante selon réponses déjà données |
| POST | `/api/onboarding` | 1 | Réponses → `ProfilSeance` + création de la séance |
| GET | `/api/seances/{id}/cadrage` | 2 | Trame, repères VAKOG, substitutions, brief 60 s |
| POST | `/api/seances/{id}/demarrer` | 3 | Paramètres 5.1 (durée, alerte 80 %, tours) + réplique d'ouverture stockée une seule fois (idempotent) |
| POST | `/api/seances/{id}/tours` | 3 | Tour apprenant `{texte, duree_ms?}` → réplique interlocuteur + tics détectés en direct |
| POST | `/api/seances/{id}/evaluation` | 4 | Clôture → `Scorecard` /20 + débrief |
| GET | `/api/seances/{id}/evaluation` | 4 | Relecture de l'évaluation stockée (404 si non évaluée) |
| GET | `/api/seances/{id}/ancrage` | 5 | Consigne du micro-exercice 90 s (critère le plus faible) |
| POST | `/api/seances/{id}/ancrage` | 5 | Réponse → note du critère ciblé, delta, niveau Shu-Ha-Ri mis à jour |
| GET | `/api/apprenants/{pseudo}/progression` | 5 | Historique et niveau par module |

Erreurs : `400` (validation), `401` (jeton absent/expiré), `404`, `409` (séance déjà évaluée), `502` (moteur IA). Corps limité à 64 Kio. Écoute `127.0.0.1` par défaut.

### 4.7 Frontend (`web/`)
- Machine à états : `accueil → moteur → phase1 → phase2 → phase3 → phase4 → phase5 → bilan`.
- Web Speech API : `SpeechRecognition` (`lang = "fr-FR"`, `interimResults = true`) ; détection de silence côté client pour mesurer les silences pleins (≥ 3 s) et `duree_ms` ; `speechSynthesis` pour la voix de l'interlocuteur (désactivable).
- Repli texte automatique si `SpeechRecognition` absent (Firefox) ou micro refusé ; bandeau d'information.
- Chronomètre visible (phase 2 : 60 s ; phase 3 : durée du module ; phase 5 : 90 s), compteur de béquilles en direct.
- Charte : fond `#1E293B`/`#0F172A`, texte `#F1F5F9`, accent `#EA580C` (contraste ≥ 4.5:1 vérifié sur texte), une action principale par écran, navigation clavier, `aria-live` pour les répliques.
- La clé API est saisie dans un champ `type=password`, envoyée une seule fois à `/api/session`, jamais stockée dans `localStorage`.

## 5. Sécurité & conformité
- Aucune donnée client ni secret dans le dépôt ; pseudonymes uniquement.
- Requêtes SQL paramétrées exclusivement.
- En-têtes : `Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff`.
- Les journaux n'enregistrent ni corps de requête, ni clé, ni transcription.
- Sortie réseau uniquement vers les 3 fournisseurs IA, et uniquement si l'utilisateur a fourni une clé.

## 6. Stratégie de tests (`python3 -m unittest discover -s tests`)

| Fichier | Couvre |
|---------|--------|
| `test_smoke.py` | Fichiers de pilotage |
| `test_specifications.py` | Présence et cohérence des documents de cadrage avec le référentiel |
| `test_config.py` | Garde-fou de périmètre (`..`, absolu externe, `:memory:`) |
| `test_referentiel.py` | 6 modules, 8 profils, 5 critères, béquilles, substitutions |
| `test_onboarding.py` | Arbre adaptatif, table de décision, valeurs par défaut |
| `test_analyse.py` | Comptage béquilles (casse, accents, frontières de mots), négations, VAKOG, débit |
| `test_scoring.py` | Bornes 0–4, total /20, cas de référence (transcriptions étalons) |
| `test_debrief.py` | Axes d'amélioration, validation du débrief distant, repli local, note identique quel que soit le moteur |
| `test_ancrage.py` | Choix du critère le plus faible, règles Shu-Ha-Ri |
| `test_storage.py` | Schéma, contraintes CHECK, cascade, base `:memory:` |
| `test_engines.py` | Moteur local reproductible ; adaptateurs avec faux transport ; masquage de clé |
| `test_server.py` | Routes sur `127.0.0.1` port éphémère (`port=0`), arrêt en fin de test |

Règles : aucun accès réseau externe, aucune écriture hors projet (bases `:memory:`), tests déterministes.
