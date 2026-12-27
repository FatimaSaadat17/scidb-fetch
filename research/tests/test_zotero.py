"""Offline checks for OAuth, metadata-only imports and RIS."""

from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from research import engine, zotero as z
from research.app import app

RIS = "TY  - JOUR\nTI  - Testing\nAU  - Mei Chen\nDO  - 10.1234/example\nAB  - private\nER  - "


@pytest.fixture
def browser(monkeypatch):
    monkeypatch.setenv("ZOTERO_CLIENT_KEY", "app")
    monkeypatch.setenv("ZOTERO_CLIENT_SECRET", "secret")
    monkeypatch.setitem(app.config, "SERVER_NAME", z.HOST)
    client = app.test_client()
    client.environ_base.update(HTTP_X_RESEARCH="1", HTTP_HOST=z.HOST)
    yield client
    z.sessions.clear()


def reply(text="", status=200, body=None):
    result = Mock(status_code=status, text=text)
    result.json.return_value = body
    return result


def connect(browser, monkeypatch):
    post = Mock(
        side_effect=[
            reply("oauth_token=temp&oauth_token_secret=temporarySecret"),
            reply("userID=42&oauth_token_secret=privateKey"),
        ]
    )
    monkeypatch.setattr(requests, "post", post)
    data = browser.post("/api/zotero/start").json
    params = parse_qs(urlsplit(data["url"]).query)
    assert params["write_access"] == ["1"] and params["all_groups"] == ["none"]
    assert "temporarySecret" not in str(data)
    browser.environ_base["HTTP_X_ZOTERO_SESSION"] = data["session"]
    callback = "/zotero/callback?oauth_token=temp&oauth_verifier=code"
    assert (
        app.test_client().get(callback, base_url="http://" + z.HOST).status_code == 400
    )
    assert browser.get(callback.replace("temp", "wrong")).status_code == 400
    result = browser.get(callback)
    assert result.status_code == 200 and "privateKey" not in result.text
    assert browser.get(callback).status_code == 400
    assert browser.post("/api/zotero/status").json == {"connected": True}
    assert post.call_count == 2
    return data["session"]


def test_unconfigured(browser, monkeypatch):
    monkeypatch.delenv("ZOTERO_CLIENT_SECRET")
    assert browser.post("/api/zotero/start").status_code == 400


def test_authorize_and_disconnect(browser, monkeypatch):
    connect(browser, monkeypatch)
    browser.post("/api/zotero/disconnect")
    assert browser.post("/api/zotero/status").status_code == 401
    assert browser.post("/api/zotero/add", json={"records": [RIS]}).status_code == 401


def test_expired(browser, monkeypatch):
    sid = connect(browser, monkeypatch)
    z.sessions[sid]["expires"] = 0
    assert browser.post("/api/zotero/add", json={"records": [RIS]}).status_code == 401


def test_partial_import_and_dedup(browser, monkeypatch):
    connect(browser, monkeypatch)
    post = Mock(
        return_value=reply(
            body={"successful": {"0": {"key": "one"}}, "failed": {"1": {}}}
        )
    )
    monkeypatch.setattr(requests, "post", post)
    other = RIS.replace("example", "other")
    result = browser.post("/api/zotero/add", json={"records": [RIS, other, RIS]})
    assert result.json == {"added": [0, 2]}
    assert post.call_args.args[0] == "https://api.zotero.org/users/42/items"
    opts = post.call_args.kwargs
    assert opts["headers"]["Zotero-API-Key"] == "privateKey"
    assert opts["allow_redirects"] is False and len(opts["json"]) == 2
    assert "private" not in str(opts["json"])
    assert browser.post("/api/zotero/add", json={"records": [RIS]}).json == {
        "added": [0]
    }
    assert post.call_count == 1


@pytest.mark.parametrize("status", [403, 429, 500])
def test_failed_import(browser, monkeypatch, status):
    connect(browser, monkeypatch)
    monkeypatch.setattr(
        requests, "post", Mock(return_value=reply("privateKey", status))
    )
    response = browser.post("/api/zotero/add", json={"records": [RIS]})
    assert response.status_code >= 400 and "privateKey" not in response.text


@pytest.mark.parametrize("records", [[], [RIS] * 51, ["invalid"]])
def test_invalid_import(browser, monkeypatch, records):
    connect(browser, monkeypatch)
    assert browser.post("/api/zotero/add", json={"records": records}).status_code == 400


def test_ris():
    paper = engine.sample().papers[0]
    record = z.ris([paper])
    assert z.item(record)["DOI"] == paper.doi
    assert "false positives" not in record
