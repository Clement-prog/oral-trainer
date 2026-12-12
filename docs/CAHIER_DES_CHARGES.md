# Oral Trainer — Cahier des charges détaillé

> Exigences fonctionnelles (EF), non fonctionnelles (ENF) et critères d'acceptation (CA).
> Toute règle pédagogique ci-dessous dérive de `REFERENTIEL_PEDAGOGIQUE.md` (sections citées entre crochets).
> Architecture : `docs/ARCHITECTURE.md`. Rédigé le 12/12/2026 (tâche #3).

## 0. Glossaire
- **Séance** : un passage complet par les 5 phases pour un module donné.
- **Profil de séance** : `{module, profil interlocuteur, pression, enjeu, trame, niveau Shu-Ha-Ri}` produit par la phase 1.
- **Tour** : une prise de parole (apprenant ou interlocuteur).
- **Scorecard** : 5 notes entières de 0 à 4 + total /20 + justifications.
- **Moteur** : `simulation` (local, sans clé), `claude`, `openai` ou `gemini`.

## 1. Acteurs & parcours global
- **Apprenant** (seul acteur humain) : choisit un moteur, s'identifie par un pseudonyme local, enchaîne les 5 phases.
- **Coach IA** : posture directe, chirurgicale, exigeante, sans complaisance mais constructive [PROJECT §1]. Pas de flatterie, chaque remarque est rattachée à un critère et à un verbatim.
- **Interlocuteur IA** : incarne l'un des 8 profils [Réf. II.4] au niveau de pression choisi.

Parcours : `Accueil → Choix moteur/clé → Phase 1 → Phase 2 → Phase 3 → Phase 4 → Phase 5 → Bilan`. Chaque phase est franchissable uniquement dans l'ordre ; la phase 5 est facultative mais proposée systématiquement.

## 2. Configuration du moteur IA

| ID | Exigence |
|----|----------|
| EF-01 | Sélecteur parmi `Simulation locale (sans clé)`, `Claude`, `OpenAI`, `Gemini` ; `Simulation locale` présélectionné. |
| EF-02 | Champ clé API (masqué) obligatoire pour les 3 moteurs distants, champ modèle facultatif (valeur par défaut documentée). |
| EF-03 | La clé vit uniquement dans la session serveur en mémoire (TTL 2 h) ; jamais en base, fichier, log, `localStorage`, ni dans une réponse API. |
| EF-04 | En cas d'échec du moteur distant : message neutre + bouton « Continuer en simulation locale » sans perdre la séance. |
| EF-05 | Le moteur `simulation` couvre les 5 phases de bout en bout sans réseau. |

## 3. Phase 1 — Onboarding adaptatif

### 3.1 Questions (3 obligatoires + 1 conditionnelle)
| # | Question | Type | Valeurs |
|---|----------|------|---------|
| Q1 | « Quelle situation voulez-vous maîtriser ? » | choix unique | voir table 3.2 (8 situations) |
| Q2 | « Qui aurez-vous en face ? » | choix unique | 8 profils [Réf. II.4] + « Je ne sais pas » |
| Q3 | « Quel niveau de pression voulez-vous affronter ? » | choix unique | `Bienveillant`, `Exigeant`, `Confrontation` |
| Q4 | « Quel est l'enjeu concret ? » (1 phrase, 10–280 caractères) | texte libre | ex. « Obtenir un budget de 40 k€ du COMEX » |

**Adaptation** : Q1 détermine le module, la liste ordonnée des profils proposés en Q2 (profils pertinents en tête) et la pression suggérée en Q3. Si Q2 = « Je ne sais pas », la question conditionnelle **Q2bis** est posée : « Votre interlocuteur réclame surtout… » → `des garanties` (Sécuritaire) · `des chiffres` (Économe/Rationnel) · `de la reconnaissance` (Orgueilleux/Dominant) · `de la nouveauté` (Exclusif/Novateur) · `du lien` (Affectif/Relationnel) · `de la rapidité` (Pragmatique) · `des preuves, il se méfie` (Paranoïaque/Méfiant) · `il cherche la faille` (Manipulateur). Si Q2bis est passée, profil par défaut du module (table 3.2).

### 3.2 Table de décision Q1 → module
| Situation (Q1) | Module | Trame par défaut | Profil par défaut | Pression suggérée |
|----------------|--------|------------------|-------------------|-------------------|
| Répondre à une question imprévue / prise de parole impromptue | m1 Réflexe & Improvisation | BLUF + What/So What/Now What | Pragmatique | Exigeant |
| Réparer une erreur ou un retard devant quelqu'un | m1 Réflexe & Improvisation | AAA | Affectif/Relationnel | Exigeant |
| Me présenter / présenter mon offre en 30 s | m2 Pitch Magnétique | Formule pitch < 30 s | Pragmatique | Bienveillant |
| Premier rendez-vous avec un dirigeant / découverte client | m3 Découverte & Dirigeant | SAMBA + Problème-Solution-Bénéfice | Économe/Rationnel | Exigeant |
| Convaincre sans forcer / faire adhérer à un changement | m4 Influence & VAKOG | Problème-Solution-Bénéfice (inversé si résistance) | Sécuritaire | Exigeant |
| Poser une limite / recadrer quelqu'un de tendu | m5 Assertivité | CALM | Orgueilleux/Dominant | Confrontation |
| Donner un feedback managérial délicat | m5 Assertivité | 4 I | Affectif/Relationnel | Exigeant |
| Négocier un prix ou résister à une attaque publique | m6 Négociation Hardball | Position-Objectif-Enjeu + ADD | Manipulateur | Confrontation |

### 3.3 Sortie
| ID | Exigence |
|----|----------|
| EF-10 | La phase produit un `ProfilSeance` complet ; toute valeur absente prend la valeur par défaut du module. |
| EF-11 | Le niveau Shu-Ha-Ri est lu dans `progression` pour (apprenant, module) ; `shu` si absent. |
| EF-12 | Le diagnostic tient en ≤ 4 écrans et ≤ 90 s ; l'apprenant peut revenir à la question précédente. |
| EF-13 | Le récapitulatif affiche : module, profil (avec sa clé de calibrage [Réf. II.4]), pression, enjeu, trame. |

## 4. Phase 2 — Cadrage & préparation stratégique

| ID | Exigence |
|----|----------|
| EF-20 | Afficher la trame recommandée avec ses étapes (ex. CALM : Clarifier → Accueillir → Lancer → Mettre en cohérence) et un exemple adapté à l'enjeu. |
| EF-21 | Afficher 3 leviers de calibrage du profil (ex. Paranoïaque : phrases ultra-courtes, strictement factuelles). |
| EF-22 | Afficher les repères VAKOG : 2 mots par canal, rappel de l'équilibre 30/30/30/10 [Réf. II.3]. |
| EF-23 | Afficher les substitutions lexicales [Réf. V.3] et la règle « zéro négation directe » [Réf. IV.2]. |
| EF-24 | Pour m3/m6 : rappel du ratio d'écoute cible (70/30 en découverte, 80–85/15–20 en négociation) [Réf. II.1]. Pour m6 : grille BATNA/MESORE et règle « Si vous acceptez X, alors… » [Réf. V.4]. |
| EF-25 | Brief de 60 s chronométré : l'apprenant prépare (notes libres non évaluées) ; rappel du protocole AMP avant de démarrer [Réf. I.3]. |
| EF-26 | Le contenu est adapté au niveau : `shu` = trame détaillée pas à pas ; `ha` = trame + variantes par profil ; `ri` = rappel en une ligne. |

## 5. Phase 3 — Simulation vocale en temps réel

### 5.1 Durées par module
| Module | Durée cible | Tours interlocuteur (moteur local) |
|--------|-------------|-----------------------------------|
| m1 | 30–90 s par réponse | 3 questions imprévues |
| m2 | 10 s puis 30 s | 2 (version 10 s, puis 30 s + 1 objection) |
| m3 | 4 min | 5 |
| m4 | 3 min | 4 |
| m5 | 3 min | 4 |
| m6 | 5 min | 6 |

### 5.2 Exigences
| ID | Exigence |
|----|----------|
| EF-30 | Chronomètre visible ; alerte à 80 % de la durée ; fin automatique proposée à 100 %. |
| EF-31 | STT navigateur `fr-FR` avec transcription intermédiaire ; repli saisie texte automatique et manuel. |
| EF-32 | TTS de l'interlocuteur (désactivable) ; la réplique est aussi affichée. |
| EF-33 | Compteur de béquilles en direct (`euh`, `du coup`, `en fait`) mis à jour à chaque tour. |
| EF-34 | L'interlocuteur applique les tactiques du référentiel selon le module et la pression (table 5.3) et chaque tour stocke la tactique utilisée. |
| EF-35 | Mesure par tour : nombre de mots, `duree_ms` (mode vocal), silences ≥ 3 s détectés côté client avant la réponse. |
| EF-36 | L'apprenant peut terminer à tout moment ; une séance abandonnée est stockée `abandonnee` et non notée. |

### 5.3 Tactiques de l'interlocuteur selon la pression
| Pression | Fréquence de déstabilisation | Tactiques autorisées |
|----------|------------------------------|----------------------|
| Bienveillant | 1 tour sur 3 | questions ouvertes, demande de précision, effet miroir |
| Exigeant | 1 tour sur 2 | + interruption, silence de 4 s, objection prix, demande de preuve chiffrée |
| Confrontation | chaque tour | + effet Columbo, ultimatum, faux dilemme, procès d'intention, cadrage accusatoire |

Le profil module le style : Paranoïaque → réponses brèves et soupçonneuses ; Orgueilleux → défis et rappels de statut ; Manipulateur → reformulations biaisées et tentatives de concession gratuite, etc.

## 6. Phase 4 — Débriefing & évaluation structurée sur 20

### 6.1 Grille (5 critères × 4 points = /20) [Réf. VI.2]
Chaque critère est noté par un **entier de 0 à 4**. Le total est la somme exacte (0–20). Descripteurs :

| Note | Clarté et architecture | Maîtrise vocale et tempo | Impact psychologique et cadrage | Écoute et réactivité tactique | Alignement et posture |
|------|------------------------|--------------------------|----------------------------------|-------------------------------|-----------------------|
| 4 | BLUF en 1re phrase, trame complète, zéro digression | Débit 120–160 mots/min, silences pleins tenus, ≤ 1 tic / 100 mots | Images mentales, zéro négation directe, orientation résultat/perte évitée, lexique calé sur le profil | Ratio cible respecté, rebond immédiat, zéro concession gratuite, pièges neutralisés | Assertif constant, ton = fond, calme sous pression, zéro excuse superflue |
| 3 | Message clé tôt, trame presque complète, 1 digression | Débit correct, 2–3 tics / 100 mots | 1 négation ou cadrage partiel | Ratio proche (±10 pts), 1 rebond tardif | 1 glissement passif ou agressif rattrapé |
| 2 | Message clé tardif, trame partielle | 4–5 tics / 100 mots ou débit hors cible | Plusieurs négations, peu d'images | 1 concession sans contrepartie ou piège subi | Postures mêlées, justification excessive |
| 1 | Pas de message clé, trame non reconnaissable | 6–8 tics / 100 mots | Discours abstrait, aucune orientation | Monologue, tactiques ignorées | Passif, agressif ou passif-agressif dominant |
| 0 | Aucune structure ou réponse vide | > 8 tics / 100 mots ou réponse vide | Contre-productif (renforce l'objection) | Capitulation ou rupture | Perte de contrôle, excuses complètes injustifiées |

### 6.2 Heuristiques du moteur de notation local (`scoring.py`, déterministe)
Sur les seuls tours `apprenant` (texte normalisé : minuscules, apostrophes unifiées, frontières de mots) :
- **Clarté** : départ 4 ; −1 si la 1re phrase dépasse 25 mots ou commence par une précaution (« alors », « donc euh », « je pense que peut-être ») ; −1 si < 50 % des marqueurs de la trame sont détectés ; −1 par phrase > 35 mots (max −2).
- **Vocal** : barème par tics / 100 mots (≤ 1 → 4 ; ≤ 3 → 3 ; ≤ 5 → 2 ; ≤ 8 → 1 ; sinon 0) ; −1 si débit mesuré hors 110–170 mots/min (uniquement si `duree_ms` connu) ; +0 en saisie texte (pas de pénalité de débit).
- **Impact** : départ 4 ; −1 par tranche de 2 négations directes (`ne … pas/jamais/plus`, `n'… pas`, `pas de`) ; −1 si aucun mot VAKOG ; −1 si aucun marqueur résultat/perte (`gain`, `résultat`, `coût de l'inaction`, `risque`, `marge`…).
- **Écoute** : départ 4 ; −1 si ratio de parole apprenant hors cible de plus de 10 points (m3/m6) ; −1 si aucune question ouverte en m3 ; −2 par concession sans structure conditionnelle « si … alors » en m6 ; −1 si une tactique adverse n'a reçu aucune réponse explicite.
- **Posture** : départ 4 ; −1 par mot proscrit des substitutions lexicales (`réduction`, `un peu cher`, `pour être honnête`) ; −1 si ≥ 2 excuses (`désolé`, `pardon`, `excusez-moi`) hors trame AAA ; −1 si marqueurs agressifs (impératifs accusatoires, « vous avez tort »).
- Toutes les notes sont bornées à [0, 4].

### 6.3 Débrief
| ID | Exigence |
|----|----------|
| EF-40 | Afficher la note /20, les 5 notes /4 avec une justification d'une phrase chacune, rattachée à un verbatim cité. |
| EF-41 | Relevé des tics : nombre par béquille, taux / 100 mots, verbatims surlignés. |
| EF-42 | 3 reformulations d'élite : verbatim original → version réécrite conforme à la trame et au lexique (moteur local : gabarits ; moteur distant : génération, validée par schéma JSON). |
| EF-43 | Ton du coach : direct, factuel, sans formule de politesse superflue ; une seule priorité d'amélioration mise en avant. |
| EF-44 | La note /20 est toujours calculée par `scoring.py`, quel que soit le moteur (auditabilité, reproductibilité). |
| EF-45 | Évaluation persistée (`evaluation`, type `simulation`) ; une séance ne peut être évaluée qu'une fois (409 sinon). |

## 7. Phase 5 — Ancrage & micro-exercice ciblé

| ID | Exigence |
|----|----------|
| EF-50 | Critère ciblé = note la plus basse de la phase 4 ; égalité départagée dans l'ordre de la grille (clarte, vocal, impact, ecoute, posture). |
| EF-51 | Consigne de 90 s spécifique au critère (ex. vocal → « reprenez votre réponse en tenant un silence plein de 3 s après chaque idée, zéro béquille ») ; chronomètre 90 s. |
| EF-52 | Seul le critère ciblé est re-noté (mêmes heuristiques) ; affichage avant → après et delta. |
| EF-53 | Évaluation persistée (`evaluation`, type `ancrage`). |
| EF-54 | Mise à jour Shu-Ha-Ri par (apprenant, module), calculée sur les 3 dernières évaluations `simulation` du module (niveau initial **Shu**). Promotion d'**un seul niveau** à la fois : **Shu → Ha** si moyenne ≥ 14/20 ; **Ha → Ri** si moyenne ≥ 17/20 et aucun critère < 3 sur la dernière. Rétrogradation d'un niveau si moyenne < 10/20. Sinon niveau inchangé. Moins de 3 évaluations → ni promotion ni rétrogradation. |
| EF-55 | Écran bilan : historique des notes du module (liste ou graphique sobre), niveau actuel, prochaine recommandation. |

## 8. Exigences non fonctionnelles

| ID | Exigence |
|----|----------|
| ENF-01 | **Stockage isolé** : unique base `data/oral_trainer.sqlite` sous la racine projet ; refus explicite de tout chemin hors projet ; tests en `:memory:`. |
| ENF-02 | Python 3.12, bibliothèque standard uniquement ; aucune installation système ; frontend sans étape de build. |
| ENF-03 | `python3 -m unittest discover -s tests` passe à 100 %, sans réseau, en < 30 s. |
| ENF-04 | Latence API locale < 200 ms (hors moteur distant) ; moteur distant : timeout 30 s. |
| ENF-05 | Accessibilité : contraste AA, navigation clavier complète, `aria-live` pour les répliques, repli texte. |
| ENF-06 | Navigateurs : Chrome/Edge (vocal complet), Safari (vocal partiel), Firefox (repli texte). |
| ENF-07 | Confidentialité : pseudonymes, aucune donnée client, aucun secret dans le dépôt ni dans les logs. |
| ENF-08 | Serveur lié à `127.0.0.1` par défaut, lancé à la demande (aucun port durable). |
| ENF-09 | Identité visuelle : ardoise/anthracite, accent `#EA580C`, une action principale par écran. |

## 9. Critères d'acceptation (recette)
- **CA-1** : avec le moteur `simulation`, un parcours complet m1 → phase 5 se termine sans réseau et produit une évaluation /20 persistée.
- **CA-2** : la transcription étalon « Euh, du coup, en fait je pense que, euh, on pourrait peut-être… » obtient `vocal ≤ 1` et 4 tics comptés (`euh` × 2, `du coup` × 1, `en fait` × 1).
- **CA-3** : une transcription conforme BLUF, sans tic ni négation, avec mots VAKOG, obtient ≥ 16/20.
- **CA-4** : `total` = somme des 5 critères dans 100 % des évaluations stockées.
- **CA-5** : `resolve_db_path("/tmp/x.sqlite")` et `resolve_db_path("../x.sqlite")` lèvent `ValueError`.
- **CA-6** : aucune réponse API ni ligne de log ne contient la clé fournie.
- **CA-7** : 3 simulations m5 à 15, 14, 16 → niveau `ha` ; puis 3 à 9, 10, 8 → retour `shu`.
- **CA-8** : Q2 = « Je ne sais pas » déclenche Q2bis ; Q2bis passée → profil par défaut du module.

## 10. Découpage en lots (ordre d'implémentation)
1. **Lot A — Socle** : `config.py` (garde-fou), `referentiel.py` (parseur + catalogue), `storage.py` (schéma) + tests.
2. **Lot B — Analyse & notation** : `analyse.py`, `scoring.py` (grille 6.1/6.2, CA-2, CA-3, CA-4) + tests.
3. **Lot C — Onboarding & cadrage** : `onboarding.py` (table 3.2, Q2bis), `cadrage.py` + tests.
4. **Lot D — Simulation locale** : `engines/local.py`, `simulation.py` (tactiques 5.3) + tests.
5. **Lot E — Ancrage & progression** : `ancrage.py` (EF-50…54, CA-7) + tests.
6. **Lot F — API HTTP** : `sessions.py`, `server.py` + tests d'intégration (port éphémère).
7. **Lot G — Frontend** : `web/` (machine à états, Web Speech API, repli texte, charte).
8. **Lot H — Moteurs distants** : adaptateurs Claude/OpenAI/Gemini avec faux transport (CA-6).
