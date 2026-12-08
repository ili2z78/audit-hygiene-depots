"""Tests de repoaudit.py : calcul du code de sortie."""

import repoaudit

FAIL_ON = ["no_ci", "unprotected_default"]


def repo(name, findings):
    """Un résultat de dépôt audité, au format de audit_repo."""
    return {"name": name, "default_branch": "main", "findings": findings}


def test_tout_conforme_donne_0():
    results = [repo("a", []), repo("b", [])]
    assert repoaudit.exit_code(results, [], FAIL_ON) == 0


def test_constat_hors_fail_on_donne_0():
    results = [repo("a", ["no_readme"])]
    assert repoaudit.exit_code(results, [], FAIL_ON) == 0


def test_constat_dans_fail_on_donne_1():
    results = [repo("a", []), repo("b", ["no_ci"])]
    assert repoaudit.exit_code(results, [], FAIL_ON) == 1


def test_erreur_donne_2_meme_avec_constat_grave():
    results = [repo("a", ["no_ci"])]
    errors = [{"repository": "b", "error": "git clone: exit 128"}]
    assert repoaudit.exit_code(results, errors, FAIL_ON) == 2
