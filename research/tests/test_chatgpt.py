"""All identity and inference fixtures are synthetic. No provider traffic."""

import json
import time
from unittest.mock import MagicMock, Mock
from urllib.parse import parse_qs, urlsplit

import pytest

jwt = pytest.importorskip("jwt")
pytest.importorskip("flask")
rsa = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.rsa")
ai = pytest.importorskip("research.chatgpt")
app = pytest.importorskip("research.app").app

BASE = "http://127.0.0.1:8511"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(ai.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(ai, "connections", {})
    monkeypatch.setattr(ai.threading, "Timer", Mock())
    monkeypatch.setattr(ai, "send", Mock(side_effect=AssertionError("unexpected HTTP")))
    browser = app.test_client()
    browser.environ_base["HTTP_X_RESEARCH"] = "1"
    return browser


def test_key_isolated_and_consent(client, monkeypatch, tmp_path, caplog):
    fake = "sk-" + "a" * 25
    response = client.post("/api/ai/key", json={"key": fake})
    assert fake not in response.text
    assert response.status_code == 404
    headers = {}
    assert client.post("/api/ai/status").status_code == 400
    assert (
        client.post(
            "/api/ai/status", headers={**headers, "Origin": "https://other.example"}
        ).status_code
        == 403
    )
    result = client.post("/api/search", data={"sample": "1"})
    assert fake not in result.text
    data = dict(
        id=result.json["id"],
        question="What errors were reported?",
        api_key=fake,
    )
    assert client.post("/api/ask", json=data).status_code == 400
    ai.send.assert_not_called()
    stream = MagicMock(status_code=200)
    stream.__enter__.return_value = stream
    claims = json.dumps(
        {"claims": [{"id": 1, "text": "One finding"}, {"id": 100, "text": "invalid"}]}
    )
    event = {
        "type": "response.completed",
        "response": {
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": claims}],
                }
            ]
        },
    }
    stream.iter_lines.return_value = [b"data: " + json.dumps(event).encode()]
    send = Mock(return_value=stream)
    monkeypatch.setattr(ai, "send", send)
    data["consent"] = "yes"
    reply = client.post("/api/ask", json=data)
    assert reply.json["claims"] == [["One finding", 1]]
    assert send.call_args.args == ("POST", ai.API + "/responses")
    payload = send.call_args.kwargs["json"]
    assert payload["store"] is False and payload["stream"] is True
    assert fake not in str(payload) + reply.text
    assert send.call_args.kwargs["headers"]["Authorization"] == "Bearer " + fake
    assert not ai.connections
    exported = client.post("/api/export", data={"id": data["id"], "papers": "0"})
    assert fake not in exported.text
    again = client.post(
        "/api/ask", data={"id": data["id"], "question": data["question"]}
    )
    assert not again.json["claims"] and send.call_count == 1
    send.side_effect = RuntimeError(fake)
    reply = client.post("/api/ask", json=data)
    assert reply.json["warnings"] and fake not in reply.text
    assert fake not in caplog.text
    assert not list(tmp_path.rglob("*"))
    assert not ai.connections


def begin(client):
    start = client.post("/api/ai/start", base_url=BASE)
    assert "no-store" in start.headers["Cache-Control"]
    url = urlsplit(start.json["url"])
    assert url.hostname == "auth.openai.com"
    params = {key: values[0] for key, values in parse_qs(url.query).items()}
    assert params["code_challenge_method"] == "S256"
    assert params["redirect_uri"] == ai.CALLBACK
    return params, {"X-Ask-Session": start.json["session"]}


def test_cancel_or_forged_callback(client):
    params, headers = begin(client)
    url = "/auth/callback?state=" + params["state"] + "&error=access_denied"
    assert app.test_client().get(url, base_url=BASE).status_code == 400
    assert (
        client.get(
            "/auth/callback?state=wrong&error=access_denied", base_url=BASE
        ).status_code
        == 400
    )
    assert client.get(url, base_url=BASE).status_code == 302
    assert client.get(url, base_url=BASE).status_code == 400
    assert client.post("/api/ai/status", headers=headers).json["error"]
    ai.send.assert_not_called()


@pytest.mark.parametrize("failure", ["", "nonce", "audience", "scope"])
def test_sign_in(client, monkeypatch, failure, tmp_path):
    params, headers = begin(client)
    signing = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(signing.public_key(), as_dict=True)
    now = int(time.time())
    token = jwt.encode(
        dict(
            iss=ai.AUTH,
            sub="synthetic",
            email="private@example.org",
            iat=now,
            exp=now + 120,
            aud="invalid" if failure == "audience" else "oaiapp_test",
            nonce="invalid" if failure == "nonce" else params["nonce"],
        ),
        signing,
        algorithm="RS256",
        headers={"kid": "test"},
    )

    def provider(method, url, **kwargs):
        res = Mock(status_code=200)
        if url.endswith("/token"):
            assert kwargs["data"]["client_id"] == "oaiapp_test"
            assert kwargs["data"]["redirect_uri"] == params["redirect_uri"]
            res.json.return_value = dict(
                id_token=token,
                access_token="private-access",
                refresh_token="private-refresh",
                expires_in=600,
                token_type="Bearer",
                scope="openid" if failure == "scope" else ai.SCOPES,
            )
        elif url.endswith("jwks.json"):
            res.json.return_value = {"keys": [dict(jwk, kid="test")]}
        elif url.endswith("/models"):
            res.json.return_value = {
                "models": [
                    dict(slug="model-a", display_name="Model A", visibility="list")
                ]
            }
        else:
            assert (
                url.endswith("/revoke") and kwargs["data"]["token"] == "private-refresh"
            )
        return res

    send = Mock(side_effect=provider)
    monkeypatch.setattr(ai, "send", send)
    reply = client.get(
        "/auth/callback",
        base_url=BASE,
        query_string=dict(
            client_id="oaiapp_test", code="private-code", state=params["state"]
        ),
    )
    assert reply.location == "/auth/finished"
    status = client.post("/api/ai/status", headers=headers)
    assert bool(status.json["models"]) == (not failure)
    assert "private" not in status.text + reply.text + str(status.headers)
    assert [p.name for p in tmp_path.rglob("*") if p.is_file()] == ["host-id"]
    assert ai.host_id() == params["ext_agent_host_id"]
    entry = ai.connections[headers["X-Ask-Session"]]
    client.post("/api/ai/disconnect", headers=headers)
    assert not (entry.access or entry.refresh or entry.verifier or entry.nonce)
    assert send.call_args.args[-1].endswith("/revoke")
    assert not ai.connections


def test_expired_connection(client):
    key = ai.register(ai.Connection(time.monotonic() + 1, access="test"))
    ai.connections[key].deadline = 0
    assert (
        client.post("/api/ai/status", headers={"X-Ask-Session": key}).status_code == 400
    )
    ai.expire(key)
    assert not ai.connections
