"""Appels à l'API GitHub : liste des dépôts et protection de branche.

Responsable : Ilian
"""

import logging
import os

import requests

log = logging.getLogger(__name__)


class ApiError(Exception):
    """Erreur qui empêche l'audit (404, 401, 403, 429, réseau) : code de sortie 2."""


def make_session():
    """Crée une requests.Session avec l'en-tête Authorization: Bearer <token>.

    Le token est lu dans os.environ["GITHUB_TOKEN"] (ou .get si on accepte sans token).
    Le token ne doit jamais être logué ni mis dans une URL.
    """
    session = requests.Session()
    session.headers["Accept"] = "application/vnd.github+json"
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        session.headers["Authorization"] = f"Bearer {token}"
        log.info("GITHUB_TOKEN défini")
    else:
        log.warning("GITHUB_TOKEN absent : appels anonymes, limités à 60 par heure")
    return session


def list_repos(session, api_url, org, timeout_s):
    """Renvoie la liste des dépôts de l'organisation.

    GET {api_url}/orgs/{org}/repos?per_page=100, en suivant response.links["next"].
    Exclut les dépôts archivés et les forks.
    Chaque élément : {"name", "default_branch", "clone_url"}.
    Lève ApiError sur 404, 401, 403, 429 ou erreur réseau.
    """
    url = f"{api_url}/orgs/{org}/repos"
    params = {"per_page": 100}
    repos = []
    while url:
        log.debug("GET %s", url)
        response = session.get(url, params=params, timeout=timeout_s)
        response.raise_for_status()
        for repo in response.json():
            if repo["archived"] or repo["fork"]:
                log.info("%s exclu (archivé ou fork)", repo["name"])
                continue
            repos.append({
                "name": repo["name"],
                "default_branch": repo["default_branch"],
                "clone_url": repo["clone_url"],
            })
        # la page suivante est dans l'en-tête Link, requests le découpe pour nous
        if "next" in response.links:
            url = response.links["next"]["url"]
            params = None  # l'URL "next" contient déjà per_page et page
        else:
            url = None
    log.info("%d dépôts trouvés dans %s", len(repos), org)
    return repos


def is_protected(session, api_url, owner, repo, branch, timeout_s):
    """Renvoie True si la branche est protégée.

    GET {api_url}/repos/{owner}/{repo}/branches/{branch}, champ "protected".
    """
    raise NotImplementedError
