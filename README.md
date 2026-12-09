# audit-hygiene-depots

Audit d'hygiène des dépôts GitHub/GitLab – Projet T1 Python ESGI

`repoaudit` liste les dépôts d'une organisation GitHub et signale ceux qui n'ont pas de CI, pas de README, pas de licence, ou une branche par défaut non protégée.

Plateforme choisie : **GitHub**

## Équipe et répartition

| Qui | Partie | Fichiers |
|---|---|---|
| Ilian | Appels à l'API GitHub : liste paginée des dépôts, exclusion des forks et archivés, protection de branche, erreurs HTTP. Organisation de test, pipeline CI, token `AUDIT_TOKEN`, `expected.json`, réponses de l'API enregistrées pour la démo. Extension : rapport partiel quand le quota s'épuise | `github_api.py`, `.github/workflows/ci.yml` |
| Tom | Appels à git : clone partiel, `git ls-tree`, timeout, cache ; les 4 contrôles. Extension : branches mortes. Bonus : tests pytest des contrôles | `git_files.py`, `checks.py` |
| Romain | Ligne de commande, config, logs, rapport JSON/texte, codes de sortie. Extension : export CSV. Bonus : tests pytest de `exit_code` | `repoaudit.py` |
| Tous | `docs/conception.md`, README (utilisation, limites, usage de l'IA), préparation de la soutenance | |

Chacun relit le code des autres avant la soutenance.

### Avancement

| Partie | État |
|---|---|
| `github_api.py` | Fait : session, liste paginée, protection, erreurs fatales / par dépôt, 403 quota ou accès interdit, réponse non JSON, enregistrement et rejeu des réponses |
| `git_files.py` | Fait : `run_git` (liste d'arguments, timeout, erreurs en `GitError`), clone partiel `--bare --filter=blob:none` gardé en cache, `git ls-tree` pour la racine et `.github/workflows/` |
| `checks.py` | Fait : les 4 contrôles et `findings_for` |
| `repoaudit.py` | Fait : arguments, config, rapport JSON et texte, codes de sortie, enchaînement |
| CI, `expected.json`, `configs/conforme-only.json`, `demo/api/` | Fait. La CI est verte depuis le commit e3f5c89 |
| Tests pytest | Fait, dans `tests/` : `test_repoaudit.py` (code de sortie), `test_checks.py` (contrôles), `test_github_api.py` (API sans réseau) |
| Paquet installable (`pyproject.toml`, commande `repoaudit`) | Fait, vérifié dans la CI |
| `docs/conception.md`, rapport d'exemple (`demo/report.json`, `demo/report.txt`) | Fait |
| Extensions : export CSV | Fait |
| Extensions : branches mortes, rapport partiel | Non réalisées |

### Utiliser `github_api.py`

```python
import github_api

session = github_api.make_session()
repos, excluded = github_api.list_repos(session, api_url, org, timeout_s)
protected = github_api.is_protected(session, api_url, org, repo["name"], repo["default_branch"], timeout_s)
```

- `repos` : liste de `{"name", "default_branch", "clone_url"}`, sans forks ni archivés
- `excluded` : noms des dépôts archivés ou forks
- toute erreur de l'API lève `github_api.ApiError`. Une erreur de `list_repos` arrête l'audit. Pour `is_protected`, si `e.fatal` est faux (ex. 404 sur un dépôt vide), seul ce dépôt va dans `errors` et l'audit continue ; si `e.fatal` est vrai (401, quota, réseau), on arrête. Dans tous les cas, sortie en 2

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

```
python repoaudit.py github acme-demo-ilian --config config.example.json
```

```
repoaudit : github / acme-demo-ilian
5 dépôts : 5 audités, 0 exclus, 0 en erreur, 4 non conformes
Par contrôle : no_ci 1, no_readme 1, no_license 1, unprotected_default 1

  repo-conforme (main) : conforme
  repo-sans-readme (main) : no_readme
  repo-sans-licence (main) : no_license
  repo-sans-ci (main) : no_ci
  repo-non-protege (main) : unprotected_default

Code de sortie : 1
```

Le code de sortie est 1 parce que `no_ci` et `unprotected_default` sont dans `fail_on`. Le rapport JSON de la même commande est dans `demo/report.json` :

```
python repoaudit.py github acme-demo-ilian --config config.example.json --format json --output demo/report.json
```

Autres exemples :

```
python repoaudit.py github acme-demo-ilian --config configs/conforme-only.json   # code 0
python repoaudit.py github organisation-qui-n-existe-pas                       # code 2
python repoaudit.py github acme-demo-ilian --format csv --output audit.csv     # export CSV
python repoaudit.py github acme-demo-ilian --limit 2 --verbose                  # 2 dépôts, logs DEBUG
```

Installé comme paquet (`pip install .`), la même chose se lance avec la commande `repoaudit`.

Tests : `pip install -r requirements.txt` puis `pytest -v`.

## Variables d'environnement

- `GITHUB_TOKEN` : token GitHub en lecture seule (facultatif sur l'organisation de test, dont les dépôts sont publics ; sans token, 60 appels par heure). En CI, il vient du secret `AUDIT_TOKEN`.
- `REPOAUDIT_RECORD_DIR` : si défini, chaque réponse de l'API est enregistrée dans ce dossier
- `REPOAUDIT_REPLAY_DIR` : si défini, les réponses de l'API sont relues dans ce dossier, sans appel réseau. Les réponses de l'organisation de test sont dans `demo/api/` :

```
REPOAUDIT_REPLAY_DIR=demo/api python repoaudit.py github acme-demo-ilian
```

Seule la réponse est enregistrée (code HTTP, quota restant, lien de page suivante, JSON), jamais la requête : le token ne peut pas s'y retrouver. Les clones git ont toujours besoin du réseau, sauf si `cache/` est déjà rempli.

## Limites

- `no_license` reconnaît les fichiers dont le nom commence par `LICENSE` ou `COPYING` (sans tenir compte de la casse), comme le demande le sujet. Un fichier `LICENCE.md` (orthographe française) n'est pas reconnu : le dépôt est signalé à tort.
- `no_ci` regarde seulement s'il existe un fichier `.yml` ou `.yaml` dans `.github/workflows/`. Il ne vérifie pas que le workflow est valide ni qu'il tourne.
- Les fichiers sont lus sur la branche par défaut uniquement.
- Une seule plateforme : GitHub. `gitlab` est accepté par la ligne de commande mais sort en 2 avec un message.
- La protection est lue avec le champ `protected` de l'API (protection de branche classique) ; une règle de ruleset n'est pas forcément vue de la même façon.
- Sans token, GitHub limite à 60 appels par heure ; un audit coûte 1 appel par page de 100 dépôts plus 1 par dépôt. Derrière le réseau de l'école, il faut un token.
- Si le quota s'épuise en cours d'audit, l'outil sort en 2 sans écrire de rapport partiel.
- Le mode rejeu ne couvre que l'API : les clones git ont encore besoin du réseau, sauf si `cache/` est déjà rempli.
- Le dépôt du projet lui-même a sa branche `main` non protégée : on a travaillé à trois directement sur `main` pour aller vite. `repoaudit` le signalerait en `unprotected_default`.

## Usage de l'IA

**Tom** : j'ai utilisé un assistant IA (Claude) comme tuteur. Pour `checks.py`, il m'a posé des questions et corrigé mes essais ; j'ai écrit et testé chaque fonction dans l'interpréteur (par exemple mon premier `startswith("COPYING", "LICENSE")` levait un TypeError, le 2e argument étant une position). Pour `git_files.py`, j'ai écrit et testé `run_git` avec lui ; il a proposé le code de `clone_bare`, `list_root_files` et `list_workflows`, que j'ai relu, testé sur l'organisation de test et que je sais expliquer. Je ne lui ai jamais donné de token.

**Ilian** : J'ai utilisé Claude tout au long de ma partie comme un tuteur pour m'accompagner, m'expliquer certains concepts et m'aider à résoudre des difficultés. J'ai réalisé moi-même la majeure partie des fichiers et du travail de développement, avec son aide ponctuelle pour comprendre, améliorer et corriger certains éléments du code.

De mon côté, j'ai également créé et préparé l'organisation de test (les 5 dépôts, la CI et les protections de branche), créé le token et le secret `AUDIT_TOKEN`, testé chaque fonction sur la vraie organisation avant de la commiter, avancé par petits commits et coordonné le groupe.

**Erreur repérée :** la première version de la CI considérait le témoin « audit → code 1 » comme réussi alors que l'outil plantait sur une fonction pas encore écrite (une exception non attrapée sort en 1 en Python). On l'a remarqué en lisant le détail du job, et Romain a corrigé `main` pour qu'un crash sorte en 2.

Je n'ai jamais communiqué de token à Claude.

**Romain** : je me suis servi de Claude comme tuteur pour `repoaudit.py`. Quand je bloquais, surtout sur argparse, la validation de la config et le format du rapport, je lui posais la question et il corrigeait mes essais. J'ai écrit les fonctions moi-même, une par commit, et je les ai testées sur l'organisation de test avant de pousser. Même chose pour l'export CSV et les tests pytest de `exit_code`. Pour le bug du crash qui sortait en 1, j'ai ajouté un `except Exception` dans la boucle de `main` : il log l'erreur et sort en 2.

Je ne lui ai jamais donné de token nonplus :p
test