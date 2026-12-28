"""Exercise the fixed local model download without fetching model weights."""

import json
from unittest.mock import MagicMock, Mock

import pytest
import requests

from research import engine, qwen
from research.app import app


@pytest.fixture
def download():
    client = app.test_client()

    def start(name=qwen.MODEL):
        return client.post(
            "/api/ollama/qwen", headers={"X-Research": "1"}, json={"confirm": name}
        )

    return start


def test_no_unconfirmed_or_repeated_pull(download, monkeypatch):
    monkeypatch.setattr(engine, "local_models", lambda: [qwen.MODEL])
    monkeypatch.setattr(
        requests.Session, "post", lambda *a, **kw: pytest.fail("unexpected pull")
    )
    assert download("other").status_code == 400
    assert json.loads(download().data) == {"ready": True}


@pytest.mark.parametrize("verified", [True, False])
def test_download_and_verify(download, monkeypatch, verified):
    monkeypatch.setattr(
        engine, "local_models", Mock(side_effect=[[], [qwen.MODEL] if verified else []])
    )
    reply = MagicMock(status_code=200)
    reply.__enter__.return_value = reply
    reply.iter_lines.return_value = [
        b'{"status":"pulling manifest"}',
        b'{"total":100,"completed":42}',
        b'{"status":"success"}',
    ]
    post = Mock(return_value=reply)
    monkeypatch.setattr(requests.Session, "post", post)
    events = [json.loads(line) for line in download().data.splitlines()]
    assert events[1] == {"percent": 42}
    assert bool(events[-1].get("ready")) == verified
    assert post.call_args.args[0] == "http://127.0.0.1:11434/api/pull"
    assert post.call_args.kwargs["json"] == {"model": qwen.MODEL, "stream": True}
    assert not post.call_args.kwargs["allow_redirects"]
    assert not qwen.pulling.locked()


def test_ollama_unavailable(download, monkeypatch):
    monkeypatch.setattr(
        engine, "local_models", Mock(side_effect=requests.ConnectionError())
    )
    assert "error" in json.loads(download().data)
    assert not qwen.pulling.locked()
