"""Appels à git : clone partiel et liste des fichiers de la branche par défaut.

Responsable : Tom
"""

import logging
import subprocess

log = logging.getLogger(__name__)


class GitError(Exception):
    """git absent, timeout, ou code de retour non nul : le dépôt va dans errors."""


def run_git(args, timeout_s):
    """Lance git avec une liste d'arguments (jamais shell=True).

    subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout_s)
    TimeoutExpired, FileNotFoundError ou returncode != 0 -> GitError.
    Renvoie stdout.
    """
    raise NotImplementedError


def clone_bare(clone_url, cache_dir, name, timeout_s):
    """git clone --bare --filter=blob:none <url> <cache_dir>/<name>.git

    Si le clone existe déjà dans le cache, on peut le réutiliser (git fetch).
    Le clone se fait sans token : l'URL ne doit contenir aucun secret.
    Renvoie le chemin du clone.
    """
    raise NotImplementedError


def list_root_files(repo_path, branch, timeout_s):
    """git ls-tree --name-only <branche> : fichiers à la racine. Renvoie une liste."""
    raise NotImplementedError


def list_workflows(repo_path, branch, timeout_s):
    """git ls-tree --name-only <branche> .github/workflows/ . Renvoie une liste."""
    raise NotImplementedError
