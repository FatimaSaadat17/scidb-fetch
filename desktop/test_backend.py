"""Test the private desktop server without opening a browser or contacting providers."""

from urllib.parse import urlsplit

from flask import Flask, make_response

from desktop import backend


def test_login_handoff(monkeypatch):
    app = Flask(__name__)
    monkeypatch.setattr(backend, "app", app)
    backend.configure("desktop-test")
    base = "http://127.0.0.1:8511"

    @app.post("/api/ai/start")
    def start():
        response = make_response({"url": "https://auth.openai.com/test"})
        response.set_cookie(
            "scidb_login", "mock-nonce", httponly=True, path="/auth/callback"
        )
        return response

    window = app.test_client()
    browser = app.test_client()
    assert browser.post("/api/ai/start").status_code == 403
    response = window.post("/api/ai/start", headers={"X-Desktop": "desktop-test"})
    assert "Set-Cookie" not in response.headers
    url = response.json["url"]
    assert url.startswith(base + "/desktop/login/")
    path = urlsplit(url).path
    redirect = browser.get(path, base_url=base)
    assert redirect.location == "https://auth.openai.com/test"
    assert "mock-nonce" in redirect.headers["Set-Cookie"]
    assert browser.get(path, base_url=base).status_code == 404
