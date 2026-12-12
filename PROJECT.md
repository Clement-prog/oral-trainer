# Oral Trainer — Communication, Négociation & Leadership

> Univers projet `oral-trainer` — créé le 12/12/2026 10:58 par Fidia Brain (`./brain create-project`).

## Objectif
Application web vocale d'entraînement en 5 phases avec onboarding adaptatif, choix du moteur IA/clé, simulateur temps réel et évaluation structurée sur 20.

## Périmètre (règle absolue)
- Dossier du projet : `/srv/projects/oral-trainer`
- Seuls chemins autorisés en écriture (`allowed_paths`) :
  - `/srv/projects/oral-trainer`
- Branche de travail : `brain/oral-trainer` (le runner commite lui-même chaque tâche validée).
- Interdits : `/srv/fidia-horizon`, `/srv/fidia-brain` et tout autre projet ou service du serveur
  (fichiers, configuration, ports, données). Lecture seule au mieux.

## Contrat de preuve
Une tâche n'est validée que si la commande de vérification réussit (code 0), lancée depuis `/srv/projects/oral-trainer` :

```
python3 -m unittest discover -s tests
```

## Moteurs
Ordre de préférence : claude → codex → gemini (repli automatique sur le suivant en cas de quota atteint).
