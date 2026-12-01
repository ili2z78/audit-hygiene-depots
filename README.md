# audit-hygiene-depots

Audit d'hygiène des dépôts GitHub/GitLab – Projet T1 Python ESGI

`repoaudit` liste les dépôts d'une organisation GitHub et signale ceux qui n'ont pas de CI, pas de README, pas de licence, ou une branche par défaut non protégée.

Plateforme choisie : **GitHub**

## Équipe et répartition

| Qui | Partie | Fichiers |
|---|---|---|
| Ilian | Appels à l'API GitHub : liste paginée des dépôts, exclusion des forks et archivés, protection de branche, gestion des erreurs HTTP (401, 403, 404, 429) | `github_api.py` |
| Tom | Appels à git : clone partiel, `git ls-tree`, timeout, cache ; les 4 contrôles | `git_files.py`, `checks.py` |
| Romain | Ligne de commande, config, logs, rapport JSON/texte, codes de sortie | `repoaudit.py` |
| Tous | Organisation de test, pipeline CI, `docs/conception.md`, README | |

Chacun relit le code des autres avant la soutenance.

## Installation

À compléter.

## Utilisation

À compléter.

## Variables d'environnement

- `GITHUB_TOKEN` : token GitHub en lecture seule

## Limites

À compléter.

## Usage de l'IA

À compléter.