"""Appels à l'API GitHub : liste des dépôts et protection de branche.

Responsable : Ilian
"""

import logging
import os

import requests

log = logging.getLogger(__name__)


class ApiError(Exception):
    """Erreur de l'API GitHub.

    fatal=True : l'audit entier ne peut pas continuer (token invalide, quota épuisé,
    réseau injoignable). fatal=False : seul l'appel en cours a échoué (ex. 404 sur la
    branche d'un dépôt vide), le dépôt va dans errors et l'audit des autres continue.
    Dans les deux cas l'outil finit en code 2.
    """

    def __init__(self, message, fatal=True):
        super().__init__(message)
        self.fatal = fatal


def api_get(session, url, params, timeout_s):
    """Fait un GET et transforme toute erreur en ApiError.

    Renvoie (response, data) : la réponse (pour response.links) et le JSON décodé.
    """
    log.debug("GET %s", url)
    try:
        response = session.get(url, params=params, timeout=timeout_s)
    except requests.Timeout:
        raise ApiError(f"timeout après {timeout_s} s")
    except requests.ConnectionError:
        raise ApiError("connexion impossible à l'API")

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
    """Crée une requests.Session avec l'en-tête Authorization: Bearer <token>.

    Le token est lu dans GITHUB_TOKEN avec os.environ.get : sans token, les appels sont
    anonymes (60 par heure). Le token n'est jamais logué ni mis dans une URL.
    """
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
    """Renvoie la liste des dépôts de l'organisation.

    GET {api_url}/orgs/{org}/repos?per_page=100, en suivant response.links["next"].
    Exclut les dépôts archivés et les forks.
    Renvoie (repos, excluded) :
    - repos : liste de {"name", "default_branch", "clone_url"}
    - excluded : noms des dépôts exclus (archivés ou forks), pour le résumé du rapport
    Toute erreur ici est fatale : sans la liste des dépôts, il n'y a pas d'audit.
    """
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
        # la page suivante est dans l'en-tête Link, requests le découpe pour nous
        if "next" in response.links:
            url = response.links["next"]["url"]
            params = None  # l'URL "next" contient déjà per_page et page
        else:
            url = None
    log.info("%d dépôts trouvés dans %s, %d exclus", len(repos), org, len(excluded))
    return repos, excluded


def is_protected(session, api_url, owner, repo, branch, timeout_s):
    """Renvoie True si la branche est protégée.

    GET {api_url}/repos/{owner}/{repo}/branches/{branch}, champ "protected".
    Lève ApiError : si e.fatal est False, seul ce dépôt est en erreur.
    """
    url = f"{api_url.rstrip('/')}/repos/{owner}/{repo}/branches/{branch}"
    _, data = api_get(session, url, None, timeout_s)
    protected = data["protected"]
    log.debug("%s/%s : branche %s protégée = %s", owner, repo, branch, protected)
    return protected
