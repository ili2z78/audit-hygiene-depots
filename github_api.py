"""Appels à l'API GitHub : liste des dépôts et protection de branche.

Responsable : Ilian
"""

import json
import logging
import os
import re

import requests

log = logging.getLogger(__name__)


class ApiError(Exception):
    """Erreur API. fatal=False : seul le dépôt en cours est touché, on continue."""

    def __init__(self, message, fatal=True):
        super().__init__(message)
        self.fatal = fatal


# REPOAUDIT_RECORD_DIR / REPOAUDIT_REPLAY_DIR : enregistrer puis rejouer les réponses
# (démo sans réseau). On n'écrit que la réponse, jamais la requête ni le token.


def _record_path(directory, url, params):
    """ex. orgs_acme_repos_per_page_100.json"""
    key = url.split("://", 1)[-1].split("/", 1)[-1]
    if params:
        key += "_" + "_".join(f"{k}_{v}" for k, v in sorted(params.items()))
    return os.path.join(directory, re.sub(r"[^A-Za-z0-9]+", "_", key).strip("_") + ".json")


def _record(directory, url, params, response):
    try:
        body = response.json()
    except ValueError:
        body = None
    saved = {
        "status": response.status_code,
        "rate_remaining": response.headers.get("X-RateLimit-Remaining"),
        "next": response.links.get("next", {}).get("url"),
        "body": body,
    }
    os.makedirs(directory, exist_ok=True)
    path = _record_path(directory, url, params)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(saved, f, indent=2, ensure_ascii=False)
    log.debug("réponse enregistrée dans %s", path)


class ReplayResponse:
    """Réponse relue depuis un fichier."""

    def __init__(self, saved):
        self.status_code = saved["status"]
        self.ok = 200 <= self.status_code < 300
        self.headers = {}
        if saved["rate_remaining"] is not None:
            self.headers["X-RateLimit-Remaining"] = saved["rate_remaining"]
        self.links = {"next": {"url": saved["next"]}} if saved["next"] else {}
        self._body = saved["body"]

    def json(self):
        if self._body is None:
            raise ValueError("pas de JSON enregistré")
        return self._body


class ReplaySession:
    """Remplace requests.Session en mode rejeu."""

    def __init__(self, directory):
        self.directory = directory
        self.headers = {}

    def get(self, url, params=None, timeout=None):
        path = _record_path(self.directory, url, params)
        try:
            with open(path, encoding="utf-8") as f:
                return ReplayResponse(json.load(f))
        except FileNotFoundError:
            raise requests.ConnectionError(f"aucune réponse enregistrée pour {url}") from None


def api_get(session, url, params, timeout_s):
    """GET avec gestion des erreurs. Renvoie (response, data)."""
    log.debug("GET %s", url)
    try:
        response = session.get(url, params=params, timeout=timeout_s)
    except requests.Timeout:
        raise ApiError(f"timeout après {timeout_s} s")
    except requests.ConnectionError:
        raise ApiError("connexion impossible à l'API")

    record_dir = os.environ.get("REPOAUDIT_RECORD_DIR")
    if record_dir:
        _record(record_dir, url, params, response)

    remaining = response.headers.get("X-RateLimit-Remaining")
    if remaining is not None:
        log.debug("quota API restant : %s", remaining)

    if response.status_code == 401:
        raise ApiError("token invalide (401)")
    if response.status_code == 429 or (response.status_code == 403 and remaining == "0"):
        raise ApiError(f"quota API épuisé ({response.status_code}), réessayer plus tard ou utiliser un token")
    if response.status_code == 403:
        raise ApiError("accès interdit (403)", fatal=False)
    if response.status_code == 404:
        raise ApiError("introuvable (404)", fatal=False)
    if not response.ok:
        raise ApiError(f"erreur HTTP {response.status_code}", fatal=False)

    # un proxy ou un portail captif peut répondre 200 avec une page HTML
    try:
        data = response.json()
    except ValueError:
        raise ApiError("réponse de l'API illisible (pas du JSON)") from None
    return response, data


def make_session():
    """Session avec le token GITHUB_TOKEN dans l'en-tête (facultatif)."""
    replay_dir = os.environ.get("REPOAUDIT_REPLAY_DIR")
    if replay_dir:
        log.warning("mode rejeu : réponses de l'API lues dans %s, aucun appel réseau", replay_dir)
        return ReplaySession(replay_dir)

    session = requests.Session()
    session.headers["Accept"] = "application/vnd.github+json"
    session.headers["X-GitHub-Api-Version"] = "2022-11-28"
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        session.headers["Authorization"] = f"Bearer {token}"
        log.info("GITHUB_TOKEN défini")
    else:
        log.warning("GITHUB_TOKEN absent : appels anonymes, limités à 60 par heure")
    return session


def list_repos(session, api_url, org, timeout_s):
    """Dépôts de l'orga, toutes pages. Renvoie (repos, excluded) ; forks et archivés exclus."""
    url = f"{api_url.rstrip('/')}/orgs/{org}/repos"
    params = {"per_page": 100}
    repos = []
    excluded = []
    while url:
        try:
            response, data = api_get(session, url, params, timeout_s)
        except ApiError as e:
            raise ApiError(f"organisation {org} : {e}", fatal=True) from None
        for repo in data:
            if repo["archived"] or repo["fork"]:
                log.info("%s exclu (archivé ou fork)", repo["name"])
                excluded.append(repo["name"])
                continue
            repos.append({
                "name": repo["name"],
                "default_branch": repo["default_branch"],
                "clone_url": repo["clone_url"],
            })
        if "next" in response.links:
            url = response.links["next"]["url"]
            params = None  # l'URL "next" contient déjà per_page et page
        else:
            url = None
    log.info("%d dépôts trouvés dans %s, %d exclus", len(repos), org, len(excluded))
    return repos, excluded


def is_protected(session, api_url, owner, repo, branch, timeout_s):
    """Champ protected de la branche."""
    url = f"{api_url.rstrip('/')}/repos/{owner}/{repo}/branches/{branch}"
    _, data = api_get(session, url, None, timeout_s)
    protected = data["protected"]
    log.debug("%s/%s : branche %s protégée = %s", owner, repo, branch, protected)
    return protected
