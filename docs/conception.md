# Conception de repoaudit

## Modules et flux de données

```
                  repoaudit.py  (arguments, config, boucle d'audit, rapport, code de sortie)
                   │        │        │
         ┌─────────┘        │        └──────────┐
         ▼                  ▼                   ▼
   github_api.py       git_files.py         checks.py
   (API GitHub)        (git en subprocess)  (4 contrôles, sans réseau)
         │                  │
         ▼                  ▼
  api.github.com      github.com (clone)  ->  cache/<dépôt>.git
```

1. `repoaudit.py` lit les arguments et la config (`--config`, sinon `repoaudit.json` s'il existe, sinon les valeurs par défaut).
2. `github_api.list_repos` récupère la liste des dépôts, page par page, et met de côté les forks et les dépôts archivés. Les dépôts de `exclude_repos` sont retirés ensuite, puis `--limit` s'applique.
3. Pour chaque dépôt :
   - `git_files.clone_bare` fait un clone partiel dans `cache/` (ou un `fetch` s'il existe déjà) ;
   - `git_files.list_root_files` et `list_workflows` lancent `git ls-tree` sur la branche par défaut ;
   - `github_api.is_protected` lit le champ `protected` de la branche par défaut ;
   - `checks.findings_for` transforme ces trois informations en liste de constats.
4. `repoaudit.py` calcule le code de sortie, construit le rapport et l'écrit sur stdout ou dans `--output`. Les logs passent par `logging` sur stderr.

Un dépôt qui échoue (clone impossible, branche introuvable) va dans `errors` et l'audit des autres continue. Une erreur qui empêche tout l'audit (organisation introuvable, token invalide, quota épuisé, réseau) arrête l'outil tout de suite. Dans les deux cas le code de sortie est 2.

## Format de la configuration

```json
{
    "api_url": "https://api.github.com",
    "fail_on": ["no_ci", "unprotected_default"],
    "exclude_repos": [],
    "cache_dir": "cache",
    "timeout_s": 10
}
```

| Clé | Rôle |
|---|---|
| `api_url` | adresse de l'API (permet de viser une autre forge) |
| `fail_on` | constats qui font sortir en 1 ; un constat absent de la liste apparaît dans le rapport sans faire échouer la CI |
| `exclude_repos` | dépôts à ne pas auditer |
| `cache_dir` | dossier des clones partiels |
| `timeout_s` | délai maximal de chaque appel à l'API et de chaque commande git |

La config est vérifiée au chargement : clé inconnue, `fail_on` qui contient un contrôle qui n'existe pas, type incorrect ou `timeout_s` négatif donnent le code 2. Le token n'est jamais dans la config : il arrive par la variable d'environnement `GITHUB_TOKEN`.

## Format du rapport

Le rapport JSON suit le format du sujet : `tool`, `platform`, `organization`, `summary` (nombre de dépôts, audités, exclus, en erreur, non conformes, et le détail par contrôle), la liste `repositories` avec les `findings` de chacun, la liste `errors`, et `exit_code`. Un exemple réel, produit sur l'organisation de test, est dans `demo/report.json`. Le même rapport existe en texte (`--format text`, par défaut) et en CSV (`--format csv`, une ligne par dépôt, dépôts en erreur compris).

## Choix techniques

**Les fichiers viennent de git, pas de l'API.** On aurait pu lister les fichiers avec l'API (`/contents`), mais cela coûte un appel par dossier et par dépôt, alors que le quota anonyme est de 60 appels par heure. Avec `git clone --bare --filter=blob:none`, git ne télécharge pas le contenu des fichiers : le clone reste léger, ne consomme pas de quota API, et il est réutilisé depuis `cache/` aux audits suivants. Chaque appel à git passe par une seule fonction, `run_git`, qui utilise une liste d'arguments (jamais `shell=True`, pour qu'un nom de dépôt ne puisse pas injecter une commande), un `timeout`, `capture_output` et la vérification du `returncode`.

**Deux niveaux d'erreur API.** `ApiError` porte un attribut `fatal`. Un 404 sur la branche d'un dépôt ne concerne que ce dépôt : il va dans `errors` et l'audit continue. Un 401, un quota épuisé ou une coupure réseau toucheraient tous les dépôts suivants : on arrête tout de suite plutôt que de produire un rapport plein d'erreurs. GitHub renvoie 403 aussi bien pour un quota épuisé que pour un accès interdit ; l'en-tête `X-RateLimit-Remaining` permet de distinguer les deux. Enfin, toute exception imprévue pendant l'audit est attrapée et donne 2 : sans cela Python sort en 1, et un crash passerait pour des défauts trouvés (la CI nous l'a montré avant que `git_files.py` soit écrit).

## Limites connues

- Une seule plateforme : GitHub. `gitlab` est accepté par la ligne de commande mais sort en 2 avec un message.
- Les contrôles portent sur la branche par défaut uniquement.
- `no_ci` vérifie qu'un fichier `.yml`/`.yaml` existe dans `.github/workflows/`, pas que le workflow est valide ni qu'il tourne.
- `no_license` ne reconnaît que `LICENSE*` et `COPYING*` : un `LICENCE.md` (orthographe française) est signalé à tort.
- La protection est lue avec le champ `protected` de l'API (protection de branche classique). Une règle de ruleset n'est pas forcément visible de la même façon.
- Le mode rejeu (`REPOAUDIT_REPLAY_DIR`) ne couvre que l'API : les clones git ont encore besoin du réseau, sauf si `cache/` est déjà rempli.
- Sans token, 60 appels par heure : un audit coûte 1 appel par page de 100 dépôts plus 1 par dépôt audité.
- Si le quota s'épuise en cours d'audit, l'outil sort en 2 sans rapport partiel (extension non réalisée).
