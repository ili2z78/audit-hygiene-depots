"""repoaudit : audit d'hygiène des dépôts d'une organisation GitHub.

Responsable : Romain
"""

import argparse
import json
import logging
import sys

log = logging.getLogger("repoaudit")

CHECKS = ["no_ci", "no_readme", "no_license", "unprotected_default"]


def parse_args(argv=None):
    """Arguments : plateforme (github|gitlab), organisation, --config, --limit,
    --format (json|text), --output, --verbose."""
    raise NotImplementedError


def load_config(path):
    """Lit le JSON de config et vérifie les clés (api_url, fail_on, exclude_repos,
    cache_dir, timeout_s). Config invalide -> code 2."""
    raise NotImplementedError


def build_report(platform, org, results, errors, excluded):
    """Construit le dict du rapport (voir le format dans le sujet)."""
    raise NotImplementedError


def render_text(report):
    """Rapport lisible pour le terminal."""
    raise NotImplementedError


def exit_code(results, errors, fail_on):
    """2 si au moins une erreur, 1 si un constat est dans fail_on, sinon 0."""
    raise NotImplementedError


def main(argv=None):
    """Enchaîne : arguments, config, logs, liste des dépôts, audit de chaque dépôt,
    rapport sur stdout (ou --output), sys.exit(code)."""
    raise NotImplementedError


if __name__ == "__main__":
    main()
