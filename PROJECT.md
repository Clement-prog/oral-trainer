# Oral Trainer — Communication, Influence & Négociation

## 1. Vision & Posture
Application web vocale et interactive d'entraînement à la prise de parole à forts enjeux, adossée intégralement au référentiel pédagogique stocké dans `REFERENTIEL_PEDAGOGIQUE.md`.
Posture du coach IA : directe, chirurgicale, exigeante et sans complaisance, tout en restant constructive.
Identité visuelle : sobre, contemporaine, contrastée (fond ardoise/anthracite, accents orange vif `#EA580C`, typographie lisible, zéro surcharge).

## 2. Architecture & Contraintes Techniques
- **Périmètre strict :** tout le code, les données SQLite (`data/oral_trainer.sqlite`), le référentiel (`REFERENTIEL_PEDAGOGIQUE.md`) et les tests restent dans `/srv/projects/oral-trainer`. Aucune écriture hors du projet.
- **Stack :** Backend Python 3.12 (FastAPI ou serveur standard propre + tests `unittest`), Frontend HTML/CSS/JS moderne autonome, Web Speech API (STT + TTS navigateur) avec mode saisie texte de repli.
- **Multi-moteurs IA configurables :** sélecteur permettant de choisir Claude, OpenAI ou Gemini et de renseigner sa clé API en session (plus un mode simulation locale autonome basé sur `REFERENTIEL_PEDAGOGIQUE.md` pour tester sans clé).
- **Contrat de preuve :** `python3 -m unittest discover -s tests` doit passer à 100 %.

## 3. Parcours en 5 Phases & 6 Modules du Référentiel
L'application combine un parcours guidé en **5 phases** et les **6 modules spécialisés** définis dans `REFERENTIEL_PEDAGOGIQUE.md` :
1. **Phase 1 — Onboarding Adaptatif :** diagnostic rapide (3–4 questions) identifiant le module cible parmi les 6 (Improvisation/Réflexe, Pitch 30s, Découverte/Dirigeant SAMBA, Influence/VAKOG, Assertivité CALM/4I, Négociation Hardball/Défense), le profil psychologique de l'interlocuteur (parmi les 8 profils), le niveau de pression (Bienveillant, Exigeant, Confrontation) et l'enjeu concret.
2. **Phase 2 — Cadrage & Préparation Stratégique :** synthèse de la trame recommandée (*BLUF*, *ADD*, *What/So What/Now What*, *CALM*, *4 I*, *AAA*, *Position-Objectif-Enjeu*), des repères VAKOG, des substitutions lexicales à respecter et brief de 60 secondes.
3. **Phase 3 — Simulation Vocale en Temps Réel :** échange oral chronométré face à un interlocuteur incarnant le profil choisi, qui teste les réflexes du référentiel (interruptions, effet miroir, silences, effet Columbo, objections prix, attaques rhétoriques) avec compteur de temps et détection des béquilles verbales (*« euh »*, *« du coup »*, *« en fait »*).
4. **Phase 4 — Débriefing & Évaluation Structurée sur 20 :** notation détaillée sur `/20` selon les **5 critères sur 4 points** du référentiel (`Clarté et architecture /4`, `Maîtrise vocale et tempo /4`, `Impact psychologique et cadrage /4`, `Écoute et réactivité tactique /4`, `Alignement et posture /4`), avec relevé des tics de langage, analyse des verbatims et 3 reformulations d'élite.
5. **Phase 5 — Ancrage & Micro-Exercice Ciblé :** répétition immédiate de 90 secondes sur le critère le moins bien noté en phase 4, avec suivi de progression *Shu – Ha – Ri* en base SQLite.

## 4. Documents de référence
- `docs/ARCHITECTURE.md` — architecture technique (couches, modules Python, schéma SQLite, API, moteurs IA, sécurité, stratégie de tests).
- `docs/CAHIER_DES_CHARGES.md` — exigences EF/ENF détaillées des 5 phases, table d'onboarding adaptatif, grille /20, critères d'acceptation, lots d'implémentation.
