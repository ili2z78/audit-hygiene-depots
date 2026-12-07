"""Tests de checks.py : les contrôles sur des listes de fichiers figées."""

import checks


def test_no_ci_sans_workflow():
    assert checks.no_ci([]) is True


def test_no_ci_avec_un_workflow_yml_ou_yaml():
    assert checks.no_ci([".github/workflows/ci.yml"]) is False
    assert checks.no_ci([".github/workflows/deploy.yaml"]) is False


def test_no_ci_ignore_les_fichiers_qui_ne_sont_pas_du_yaml():
    assert checks.no_ci([".github/workflows/notes.md"]) is True


def test_no_readme():
    assert checks.no_readme(["LICENSE", "main.py"]) is True
    assert checks.no_readme(["README.md"]) is False
    assert checks.no_readme(["readme.txt"]) is False


def test_no_license():
    assert checks.no_license(["README.md"]) is True
    assert checks.no_license(["LICENSE"]) is False
    assert checks.no_license(["COPYING.txt"]) is False


def test_unprotected_default():
    assert checks.unprotected_default(False) is True
    assert checks.unprotected_default(True) is False


def test_findings_for_depot_conforme():
    root = ["README.md", "LICENSE", ".github"]
    workflows = [".github/workflows/ci.yml"]
    assert checks.findings_for(root, workflows, True) == []


def test_findings_for_plusieurs_defauts():
    findings = checks.findings_for(["main.py"], [], False)
    assert findings == ["no_ci", "no_readme", "no_license", "unprotected_default"]
