"""repoaudit : audit d'hygiène des dépôts d'une organisation GitHub.

Responsable : Romain
"""

import argparse
import csv
import io
import json
import logging
import os
import sys

import checks
import git_files
import github_api

log = logging.getLogger("repoaudit")

CHECKS = ["no_ci", "no_readme", "no_license", "unprotected_default"]
DEFAULT_CONFIG = {
    "api_url": "https://api.github.com",
    "fail_on": ["no_ci", "unprotected_default"],
    "exclude_repos": [],
    "cache_dir": "cache",
    "timeout_s": 10,
}


class ConfigError(Exception):
    """Config absente ou invalide : code de sortie 2"""

def parse_args(argv=None):
    """Arguments : plateforme (github|gitlab), organisation, --config, --limit, --format (json|text), --output, --verbose."""
    parser = argparse.ArgumentParser(
        prog="repoaudit",
        description="Audit d'hygiène des dépôts d'une organisation GitHub.",
    )
    parser.add_argument("plateforme", choices=["github", "gitlab"],
                        help="forge à auditer")
    parser.add_argument("organisation",
                        help="nom de l'organisation GitHub")
    parser.add_argument("--config", default=None,
                        help="configuration JSON (défaut : repoaudit.json s'il existe)")
    parser.add_argument("--limit", type=int, default=None,
                        help="nombre maximum de dépôts audités")
    parser.add_argument("--format", choices=["json", "text", "csv"], default="text",
                        help="format du rapport (défaut : text)")
    parser.add_argument("--output", default=None,
                        help="fichier où écrire le rapport (défaut : stdout)")
    parser.add_argument("--verbose", action="store_true",
                        help="logs DEBUG (chaque appel API et commande git)")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit doit être un entier supérieur ou égal à 1")
    return args

def exit_code(results, errors, fail_on):
    """2 si au moins une erreur, 1 si un constat est dans fail_on, sinon 0."""
    if errors:
        return 2
    for repo in results:
        for finding in repo["findings"]:
            if finding in fail_on:
                return 1
    return 0


def load_config(path):
    """Lit le JSON de config et vérifie les clés (api_url, fail_on, exclude_repos,
    cache_dir, timeout_s). Config invalide -> code 2."""
    if path is None:
        if not os.path.exists("repoaudit.json"):
            log.info("pas de repoaudit.json : configuration par défaut")
            return dict(DEFAULT_CONFIG)
        path = "repoaudit.json"
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except OSError as e:
        raise ConfigError(f"impossible de lire {path} : {e}")
    except json.JSONDecodeError as e:
        raise ConfigError(f"{path} n'est pas un JSON valide : {e}")
    if not isinstance(data, dict):
        raise ConfigError(f"{path} doit contenir un objet JSON {{...}}")
    unknown = set(data) - set(DEFAULT_CONFIG)
    if unknown:
        raise ConfigError(f"clés inconnues dans {path} : {', '.join(sorted(unknown))}")

    config = dict(DEFAULT_CONFIG)
    config.update(data)
    if not isinstance(config["api_url"], str) or not config["api_url"]:
        raise ConfigError("api_url doit être une chaîne non vide")
    if not isinstance(config["fail_on"], list) or any(c not in CHECKS for c in config["fail_on"]):
        raise ConfigError(f"fail_on doit être une liste prise dans {CHECKS}")
    if not isinstance(config["exclude_repos"], list) or not all(isinstance(n, str) for n in config["exclude_repos"]):
        raise ConfigError("exclude_repos doit être une liste de noms de dépôts")
    if not isinstance(config["cache_dir"], str) or not config["cache_dir"]:
        raise ConfigError("cache_dir doit être une chaîne non vide")
    timeout = config["timeout_s"]
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ConfigError("timeout_s doit être un nombre positif")
    log.debug("configuration chargée depuis %s", path)
    return config


def build_report(platform, org, results, errors, excluded, code):
    """Construit le dict du rapport (voir le format dans le sujet).

    results : un dict {name, default_branch, findings} par dépôt audité
    errors : un dict {repository, error} par dépôt qui n'a pas pu être audité
    excluded : noms des dépôts exclus (forks, archivés, exclude_repos)
    code : code de sortie calculé par exit_code
    """
    by_check = {check: 0 for check in CHECKS}
    non_compliant = 0
    for repo in results:
        if repo["findings"]:
            non_compliant += 1
        for finding in repo["findings"]:
            by_check[finding] += 1
    return {
        "tool": "repoaudit",
        "platform": platform,
        "organization": org,
        "summary": {
            "repositories": len(results) + len(excluded) + len(errors),
            "audited": len(results),
            "excluded": len(excluded),
            "errors": len(errors),
            "non_compliant": non_compliant,
            "by_check": by_check,
        },
        "repositories": results,
        "errors": errors,
        "exit_code": code,
    }


def render_text(report):
    """Rapport lisible pour le terminal."""
    s = report["summary"]
    by_check = ", ".join(f"{check} {count}" for check, count in s["by_check"].items())
    lines = [
        f"repoaudit : {report['platform']} / {report['organization']}",
        f"{s['repositories']} dépôts : {s['audited']} audités, {s['excluded']} exclus, "
        f"{s['errors']} en erreur, {s['non_compliant']} non conformes",
        f"Par contrôle : {by_check}",
        "",
    ]
    for repo in report["repositories"]:
        findings = ", ".join(repo["findings"]) or "conforme"
        lines.append(f"  {repo['name']} ({repo['default_branch']}) : {findings}")
    if report["errors"]:
        lines.append("")
        lines.append("Erreurs :")
        for err in report["errors"]:
            lines.append(f"  {err['repository']} : {err['error']}")
    lines.append("")
    lines.append(f"Code de sortie : {report['exit_code']}")
    return "\n".join(lines)

def render_csv(report):
    """Une ligne par dépôt (audité ou en erreur), pour un tableur."""
    fields = ["repository", "default_branch", "status", *CHECKS, "error"]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for repo in report["repositories"]:
        row = {
            "repository": repo["name"],
            "default_branch": repo["default_branch"],
            "status": "non conforme" if repo["findings"] else "conforme",
        }
        for check in CHECKS:
            row[check] = "oui" if check in repo["findings"] else "non"
        writer.writerow(row)
    for err in report["errors"]:
        writer.writerow({"repository": err["repository"], "status": "erreur", "error": err["error"]})
    return out.getvalue().rstrip("\n")

def audit_repo(session, config, org, repo):
    """Audite un dépôt : renvoie {name, default_branch, findings}.

    Lève git_files.GitError ou github_api.ApiError si le dépôt n'a pas pu être audité.
    """
    timeout = config["timeout_s"]
    branch = repo["default_branch"]
    path = git_files.clone_bare(repo["clone_url"], config["cache_dir"], repo["name"], timeout)
    root_files = git_files.list_root_files(path, branch, timeout)
    workflows = git_files.list_workflows(path, branch, timeout)
    protected = github_api.is_protected(session, config["api_url"], org, repo["name"], branch, timeout)
    findings = checks.findings_for(root_files, workflows, protected)
    return {"name": repo["name"], "default_branch": branch, "findings": findings}


def main(argv=None):
    """Enchaîne : arguments, config, logs, liste des dépôts, audit de chaque dépôt,
    rapport sur stdout (ou --output), sys.exit(code)."""
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s : %(message)s",
        stream=sys.stderr,
    )

    if args.plateforme != "github":
        log.error("plateforme %s non prise en charge : seul github est implémenté", args.plateforme)
        sys.exit(2)

    try:
        config = load_config(args.config)
    except ConfigError as e:
        log.error("configuration invalide : %s", e)
        sys.exit(2)
    session = github_api.make_session()
    try:
        repos, excluded = github_api.list_repos(
            session, config["api_url"], args.organisation, config["timeout_s"])
    except github_api.ApiError as e:
        log.error("impossible de lister les dépôts : %s", e)
        sys.exit(2)

    to_audit = []
    for repo in repos:
        if repo["name"] in config["exclude_repos"]:
            log.info("%s exclu par la configuration", repo["name"])
            excluded.append(repo["name"])
        else:
            to_audit.append(repo)
    if args.limit is not None:
        to_audit = to_audit[:args.limit]
    results = []
    errors = []
    for repo in to_audit:
        log.info("audit de %s", repo["name"])
        try:
            results.append(audit_repo(session, config, args.organisation, repo))
        except github_api.ApiError as e:
            if e.fatal:
                log.error("audit interrompu : %s", e)
                sys.exit(2)
            log.warning("%s non audité : %s", repo["name"], e)
            errors.append({"repository": repo["name"], "error": str(e)})
        except git_files.GitError as e:
            log.warning("%s non audité : %s", repo["name"], e)
            errors.append({"repository": repo["name"], "error": str(e)})
        except Exception:
            log.exception("erreur inattendue pendant l'audit de %s", repo["name"])
            sys.exit(2)
    code = exit_code(results, errors, config["fail_on"])
    report = build_report("github", args.organisation, results, errors, excluded, code)
    if args.format == "json":
        text = json.dumps(report, indent=2, ensure_ascii=False)
    elif args.format == "csv":
        text = render_csv(report)
    else:
        text = render_text(report)

    if args.output:
        try:
            os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError as e:
            log.error("impossible d'écrire le rapport dans %s : %s", args.output, e)
            sys.exit(2)
        log.info("rapport écrit dans %s", args.output)
    else:
        sys.stdout.write(text + "\n")
    sys.exit(code)


if __name__ == "__main__":
    main()        
