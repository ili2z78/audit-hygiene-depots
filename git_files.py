"""Appels à git : clone partiel et liste des fichiers de la branche par défaut.

Responsable : Tom
"""

import logging
import os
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
    try:
        result = subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        raise GitError(f"git {args[0]} : timeout après {timeout_s} s")
    except FileNotFoundError:
        raise GitError("git est introuvable sur cette machine")
    if result.returncode != 0:
        raise GitError(f"git {args[0]} a échoué (code {result.returncode}) : {result.stderr.strip()}")
    return result.stdout



def clone_bare(clone_url, cache_dir, name, timeout_s):
    """git clone --bare --filter=blob:none <url> <cache_dir>/<name>.git

    Si le clone existe déjà dans le cache, on peut le réutiliser (git fetch).
    Le clone se fait sans token : l'URL ne doit contenir aucun secret.
    Renvoie le chemin du clone.
    """
    path = os.path.join(cache_dir, name + ".git")
    if os.path.isdir(path):
        log.debug("%s : clone déjà dans le cache, mise à jour", name)
        run_git(["-C", path, "fetch", "--quiet", "origin", "+refs/heads/*:refs/heads/*"], timeout_s)
    else:
        log.debug("%s : clone dans %s", name, path)
        os.makedirs(cache_dir, exist_ok=True)
        run_git(["clone", "--quiet", "--bare", "--filter=blob:none", clone_url, path], timeout_s)
    return path


def list_root_files(repo_path, branch, timeout_s):
    """git ls-tree --name-only <branche> : fichiers à la racine. Renvoie une liste."""
    output = run_git(["-C", repo_path, "ls-tree", "--name-only", branch], timeout_s)
    return output.splitlines()


def list_workflows(repo_path, branch, timeout_s):
    """git ls-tree --name-only <branche> .github/workflows/ . Renvoie une liste."""
    output = run_git(["-C", repo_path, "ls-tree", "--name-only", branch, ".github/workflows/"], timeout_s)
    return output.splitlines()

