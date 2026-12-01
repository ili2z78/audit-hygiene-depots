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

## Organisation de test

L'outil est testé sur l'organisation [acme-demo-ilian](https://github.com/acme-demo-ilian). Elle contient 5 dépôts publics. Chacun a un seul défaut, celui de son nom :

| Dépôt | README | Licence | CI | `main` protégée | Constat attendu |
|---|---|---|---|---|---|
| `repo-conforme` | oui | oui | oui | oui | aucun |
| `repo-sans-readme` | non | oui | oui | oui | `no_readme` |
| `repo-sans-licence` | oui | non | oui | oui | `no_license` |
| `repo-sans-ci` | oui | oui | non | oui | `no_ci` |
| `repo-non-protege` | oui | oui | oui | non | `unprotected_default` |

La CI de ces dépôts est un workflow minimal (`.github/workflows/ci.yml`). La protection est une règle de branche classique sur `main` (« Require a pull request before merging »).

Si vous modifiez un de ces dépôts, gardez-lui son défaut et rien d'autre. Sinon l'audit ne donnera plus le résultat attendu.

## Installation

Prérequis : Python 3.14 et git en ligne de commande.

```
git clone https://github.com/ili2z78/audit-hygiene-depots.git
cd audit-hygiene-depots
python -m venv .venv
```

Activer le venv :

- Windows (PowerShell) : `.venv\Scripts\activate`
- Linux / macOS : `source .venv/bin/activate`

Puis installer les dépendances :

```
pip install -r requirements.txt
```

Sous Windows, si PowerShell refuse d'activer le venv (« l'exécution de scripts est désactivée »), lancer une fois `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Utilisation

À compléter.

## Variables d'environnement

- `GITHUB_TOKEN` : token GitHub en lecture seule

## Limites

À compléter.

## Usage de l'IA

À compléter.