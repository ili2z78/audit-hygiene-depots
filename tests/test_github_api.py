"""Tests de github_api.py, sans réseau : une fausse session renvoie des réponses préparées."""

from pathlib import Path

import pytest

import github_api

API = "https://api.github.com"
DEMO_API = Path(__file__).resolve().parent.parent / "demo" / "api"


class FakeResponse:
    def __init__(self, status, body=None, links=None, headers=None):
        self.status_code = status
        self.ok = 200 <= status < 300
        self._body = body
        self.links = links or {}
        self.headers = headers or {}

    def json(self):
        if self._body is None:
            raise ValueError("pas du JSON")
        return self._body


class FakeSession:
    """Renvoie les réponses dans l'ordre et garde les URL appelées."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.urls = []

    def get(self, url, params=None, timeout=None):
        self.urls.append(url)
        return self.responses.pop(0)


def repo(name, archived=False, fork=False):
    return {"name": name, "archived": archived, "fork": fork,
            "default_branch": "main", "clone_url": f"https://github.com/acme/{name}.git"}


def test_list_repos_suit_la_pagination_et_exclut_forks_et_archives():
    page2 = f"{API}/organizations/1/repos?per_page=100&page=2"
    session = FakeSession(
        FakeResponse(200, [repo("a"), repo("vieux", archived=True)], links={"next": {"url": page2}}),
        FakeResponse(200, [repo("b"), repo("copie", fork=True)]),
    )
    repos, excluded = github_api.list_repos(session, API, "acme", 10)
    assert [r["name"] for r in repos] == ["a", "b"]
    assert excluded == ["vieux", "copie"]
    assert session.urls[1] == page2


def test_organisation_introuvable_est_fatale():
    session = FakeSession(FakeResponse(404, {"message": "Not Found"}))
    with pytest.raises(github_api.ApiError) as e:
        github_api.list_repos(session, API, "absente", 10)
    assert e.value.fatal is True


def test_404_sur_une_branche_ne_concerne_que_le_depot():
    session = FakeSession(FakeResponse(404, {"message": "Branch not found"}))
    with pytest.raises(github_api.ApiError) as e:
        github_api.is_protected(session, API, "acme", "vide", "main", 10)
    assert e.value.fatal is False


def test_403_avec_quota_a_zero_est_un_quota_epuise():
    session = FakeSession(FakeResponse(403, {}, headers={"X-RateLimit-Remaining": "0"}))
    with pytest.raises(github_api.ApiError) as e:
        github_api.is_protected(session, API, "acme", "a", "main", 10)
    assert e.value.fatal is True
    assert "quota" in str(e.value)


def test_403_avec_quota_restant_est_un_acces_interdit():
    session = FakeSession(FakeResponse(403, {}, headers={"X-RateLimit-Remaining": "42"}))
    with pytest.raises(github_api.ApiError) as e:
        github_api.is_protected(session, API, "acme", "a", "main", 10)
    assert e.value.fatal is False


def test_token_invalide_est_fatal():
    session = FakeSession(FakeResponse(401, {}))
    with pytest.raises(github_api.ApiError) as e:
        github_api.is_protected(session, API, "acme", "a", "main", 10)
    assert e.value.fatal is True


def test_reponse_html_au_lieu_de_json():
    session = FakeSession(FakeResponse(200, None))
    with pytest.raises(github_api.ApiError):
        github_api.is_protected(session, API, "acme", "a", "main", 10)


def test_is_protected_lit_le_champ_protected():
    session = FakeSession(FakeResponse(200, {"protected": True}))
    assert github_api.is_protected(session, API, "acme", "a", "main", 10) is True


def test_le_token_va_dans_l_en_tete_et_n_est_pas_logue(monkeypatch, caplog):
    monkeypatch.delenv("REPOAUDIT_REPLAY_DIR", raising=False)
    monkeypatch.setenv("GITHUB_TOKEN", "faux-token-123")
    caplog.set_level("DEBUG")
    session = github_api.make_session()
    assert session.headers["Authorization"] == "Bearer faux-token-123"
    assert "faux-token-123" not in caplog.text


def test_rejeu_des_reponses_enregistrees(monkeypatch):
    monkeypatch.setenv("REPOAUDIT_REPLAY_DIR", str(DEMO_API))
    session = github_api.make_session()
    repos, excluded = github_api.list_repos(session, API, "acme-demo-ilian", 10)
    assert len(repos) == 5
    assert github_api.is_protected(session, API, "acme-demo-ilian", "repo-non-protege", "main", 10) is False
