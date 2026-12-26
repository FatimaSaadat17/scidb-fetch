"""Local dashboard and cross-repository discovery regression checks."""

from io import BytesIO
from unittest.mock import Mock

import pytest

from research import engine, ragflow, zotero
from .test_engine import work


@pytest.fixture
def client():
    pytest.importorskip("flask")
    from research.app import app

    client = app.test_client()
    client.environ_base["HTTP_X_RESEARCH"] = "1"
    return client


def test_name_and_paper_seed(monkeypatch):
    records = [
        work(1, "Different release", "We trained on the CIFAR-100 dataset."),
        work(2, "Seed", "We evaluated on CIFAR-10 with ten folds."),
        work(3, "Similar", "We trained on CIFAR10 images and tested our classifier."),
        work(4, "Survey", "We never trained on the CIFAR-10 dataset."),
        work(5, "Missing anchor", "We trained on a completely different collection."),
    ]

    def lookup(url, **kwargs):
        assert url in (engine.OA, engine.CROSSREF)
        return {"results": records}

    monkeypatch.setattr(engine, "read_json", lookup)
    recommend = Mock(return_value=[records[-1]])
    monkeypatch.setattr(engine.providers, "recommendations", recommend)
    r = engine.search("CIFAR-10", seed_doi="10.1234/2")
    recommend.assert_called_once_with("10.1234/2")
    assert [(p.title, bool(p.use)) for p in r.papers] == [
        ("Similar", True),
        ("Survey", False),
    ]


def test_local(client):
    assert client.get("/").status_code == 200
    assert (
        client.post(
            "/api/search", headers={"Origin": "https://example.org"}
        ).status_code
        == 403
    )
    result = client.post("/api/search", data={"sample": 1}).json
    assert result["papers"][0]["original"]
    data = {"id": result["id"], "question": "What errors were reported?"}
    assert "45 false" in client.post("/api/ask", data=data).json["rows"][0]["text"]
    assert (
        b"TY  -"
        in client.post("/api/export", data={**data, "papers": "0", "ris": 1}).data
    )
    assert client.post("/api/ask", data={"id": "expired"}).status_code == 400


def test_library_only(client, monkeypatch):
    monkeypatch.setattr(engine, "search", lambda *a, **kw: pytest.fail("Public lookup"))
    monkeypatch.setattr(
        zotero,
        "desktop_rows",
        lambda *a: [
            (
                "PARENT01",
                {"itemType": "journalArticle", "title": "Study of RCLD images"},
            )
        ],
    )
    result = client.post(
        "/api/search", data={"query": "RCLD", "library": "desktop", "private": 1}
    ).json
    assert result["papers"][0]["title"] == "Study of RCLD images"


def test_identify(client, monkeypatch):
    pypdf = pytest.importorskip("pypdf")
    page = Mock()
    page.extract_text.return_value = "Article DOI 10.1234/abc. We used the River Atlas dataset and GSE1234. Data available at 10.5281/zenodo.123.\nReferences\nMNIST"
    monkeypatch.setattr(
        pypdf, "PdfReader", lambda _: Mock(is_encrypted=False, pages=[page])
    )
    result = client.post(
        "/api/identify", data={"pdf": (BytesIO(b"%PDF-1.4"), "paper.pdf")}
    ).json
    assert result["paper"] == "10.1234/abc"
    assert [c["name"] for c in result["choices"]] == [
        "10.5281/zenodo.123",
        "GSE1234",
        "River Atlas",
    ]
    assert (
        client.post(
            "/api/identify", data={"pdf": (BytesIO(b"bad"), "test.pdf")}
        ).status_code
        == 400
    )


def test_ragflow(client, monkeypatch):
    for key, value in [
        ("BASE_URL", "https://index.example"),
        ("API_KEY", "secret"),
        ("DATASET_IDS", "one,two"),
    ]:
        monkeypatch.setenv("RAGFLOW_" + key, value)
    response = Mock()
    response.json.return_value = {
        "code": 0,
        "data": {
            "chunks": [
                {"document_name": "A", "content": "About " + engine.SAMPLE},
                {"document_name": "B", "content": "unrelated"},
            ]
        },
    }
    post = Mock(return_value=response)
    monkeypatch.setattr(ragflow.requests, "post", post)
    key = client.post("/api/search", data={"sample": 1}).json["id"]
    data = {"id": key, "question": "errors"}
    client.post("/api/ask", data=data)
    post.assert_not_called()
    result = client.post("/api/ask", data={**data, "ragflow": 1}).json
    assert [p["title"] for p in result["extra"]] == ["A"]
    assert post.call_args.kwargs["json"]["dataset_ids"] == ["one", "two"]
    assert "secret" not in str(result)


def test_accession_fulltext(monkeypatch):
    def lookup(url, **params):
        if url == engine.PMC + "/search":
            return {
                "resultList": {
                    "result": [
                        {"pmcid": "PMC123", "title": "Tumour study"},
                        {"pmcid": "PMC456", "title": "Unrelated"},
                    ]
                }
            }
        return {}

    monkeypatch.setattr(engine, "read_json", lookup)
    monkeypatch.setattr(
        engine,
        "full_text",
        lambda pid: [("Methods", "We used GSE10072 for validation.")]
        if pid == "PMC123"
        else [],
    )
    r = engine.search("GSE10072")
    assert [p.url for p in r.papers] == ["https://europepmc.org/articles/PMC123"]
    assert "Methods" in r.papers[0].use


def test_ask_links_only_experimental_sentences(client, monkeypatch):
    review = engine.Review("", "RiverSet", [])
    for sentence in (
        "RiverSet was used for validation.",
        "We used RiverSet.",
        "We never used RiverSet.",
        "Other papers cite RiverSet.",
    ):
        paper = engine.Paper("Paper", "", "", None, [], sentence)
        engine.extract(paper, review)
        review.papers.append(paper)
    monkeypatch.setattr(engine, "search", lambda *args, **kwargs: review)
    result = client.post("/api/search", data={"query": "RiverSet"}).json
    assert [p["searchable"] for p in result["papers"]] == [True, True, False, False]
    rows = client.post(
        "/api/ask",
        data={"id": result["id"], "question": "Which studies used this dataset?"},
    ).json["rows"]
    assert {r["use"] for r in rows} == {
        "Abstract · RiverSet was used for validation.",
        "Abstract · We used RiverSet.",
    }


def test_cited_study_limits_reach_model_without_promoting_use(client, monkeypatch):
    from research import chatgpt

    review = engine.sample()
    paper = engine.Paper(
        "Follow-up study",
        "10.1234/related",
        "",
        2024,
        [],
        "Our study was limited by a small sample size.",
        reasons={"Cites the description candidate"},
    )
    engine.extract(paper, review)
    review.papers.append(paper)
    monkeypatch.setattr(engine, "search", lambda *args, **kwargs: review)
    result = client.post("/api/search", data={"query": "RCLD"}).json
    assert result["papers"][1]["study_context"] and not paper.use
    model = Mock(
        return_value={
            "claims": [{"text": "The study reported a small sample.", "id": 1}]
        }
    )
    monkeypatch.setattr(chatgpt, "complete", model)
    data = {
        "id": result["id"],
        "question": "What limitations did cited papers report?",
        "consent": "yes",
        "api_key": "sk-" + "b" * 25,
    }
    answer = client.post("/api/ask", json=data).json
    assert answer["rows"][0]["unverified"] and answer["claims"]
    assert answer["warnings"]
    evidence = model.call_args.args[-1]["evidence"]
    assert len(evidence) == 1 and "small sample" in evidence[0]["passage"]
    assert evidence[0]["role"] == "Citation only"
    assert all(
        p != paper for _, p, *_ in engine.retrieve(review, "Which studies used it?")
    )


def test_citation_with_no_text_does_not_call_model(client, monkeypatch):
    from research import chatgpt

    review = engine.sample()
    p = engine.Paper(
        "Citation", "", "", 2024, [], "", reasons={"OpenAlex bibliography"}
    )
    review.papers.append(p)
    monkeypatch.setattr(engine, "search", lambda *args, **kwargs: review)
    model = Mock()
    monkeypatch.setattr(chatgpt, "complete", model)
    key = client.post("/api/search", data={"query": "RCLD"}).json["id"]
    result = client.post(
        "/api/ask",
        json={
            "id": key,
            "question": "Limitations in referenced papers?",
            "api_key": "sk-" + "b" * 25,
            "consent": "yes",
        },
    ).json
    assert not result["rows"] and "No relevant study text" in result["warnings"][0]
    model.assert_not_called()


def test_local_model_picker(client, monkeypatch):
    service = Mock()
    service.get.return_value.status_code = 200
    service.get.return_value.json.return_value = {
        "models": [
            {"name": "local:4b"},
            {"name": "remote:cloud"},
            {"name": "alias", "remote_host": "https://example.org"},
            {"name": "large:70b-cloud"},
            {"name": "another", "remote_model": "cloud-name"},
        ]
    }
    monkeypatch.setattr(engine.requests.Session, "get", service.get)
    assert client.get("/api/ollama/models").json == {"models": ["local:4b"]}
    assert service.get.call_args.args[0] == "http://127.0.0.1:11434/api/tags"
    assert not service.get.call_args.kwargs["allow_redirects"]
    service.get.side_effect = engine.requests.ConnectionError()
    assert client.get("/api/ollama/models").status_code == 503


def test_only_selected_local_model_receives_evidence(client, monkeypatch):
    available = Mock(return_value=["local:4b"])
    monkeypatch.setattr(engine, "local_models", available)
    model = Mock(side_effect=[{"terms": []}, {"claims": [{"id": 1, "text": "Draft"}]}])
    monkeypatch.setattr(engine, "local_json", model)
    key = client.post("/api/search", data={"sample": "1"}).json["id"]
    data = {"id": key, "question": "What errors were reported?"}
    assert not client.post("/api/ask", data=data).json["claims"]
    available.assert_not_called()
    rejected = client.post("/api/ask", data={**data, "model": "remote:cloud"}).json
    assert rejected["warnings"] and rejected["rows"]
    model.assert_not_called()
    result = client.post("/api/ask", data={**data, "model": "local:4b"}).json
    assert result["source"] == "Ollama" and result["claims"] == [["Draft", 1]]
    assert all(call.args[0] == "local:4b" for call in model.call_args_list)


def test_default_qwen_is_installed_and_configurable(client, monkeypatch):
    monkeypatch.delenv("SCIDB_QWEN_MODEL", raising=False)
    monkeypatch.setattr(engine, "local_models", lambda: ["qwen2.5:7b", "qwen3.5:4b"])
    assert client.get("/api/options").json["qwen"] == "qwen3.5:4b"
    monkeypatch.setenv("SCIDB_QWEN_MODEL", "qwen2.5:7b")
    assert client.get("/api/options").json["qwen"] == "qwen2.5:7b"
    key = client.post("/api/search", data={"sample": "1"}).json["id"]
    model = Mock(return_value={"claims": [{"id": 1, "text": "Cited result"}]})
    monkeypatch.setattr(engine, "local_json", model)
    data = {"id": key, "question": "What errors were reported?", "provider": "qwen"}
    answer = client.post("/api/ask", data=data).json
    assert model.call_count == 1 and model.call_args.args[0] == "qwen2.5:7b"
    assert answer["source"] == "Qwen"
    monkeypatch.setenv("SCIDB_QWEN_MODEL", "")
    assert not client.get("/api/options").json["qwen"]
    assert client.post("/api/ask", data=data).json["warnings"]
    assert model.call_count == 1


def test_chatgpt_is_exclusive_even_on_error(client, monkeypatch):
    from research import chatgpt, claude

    local = Mock()
    other = Mock()
    extra = Mock()
    monkeypatch.setattr(engine, "local_models", local)
    monkeypatch.setattr(claude, "complete", other)
    monkeypatch.setattr(ragflow, "passages", extra)
    monkeypatch.setattr(chatgpt, "current", lambda: Mock(client="registered"))
    gpt = Mock(side_effect=chatgpt.ProviderError("Plan unavailable"))
    monkeypatch.setattr(chatgpt, "complete", gpt)
    key = client.post("/api/search", data={"sample": "1"}).json["id"]
    headers = {"X-Ask-Session": "mock"}
    data = {
        "id": key,
        "question": "Errors?",
        "consent": "yes",
        "provider": "plan",
        "remote_model": "selected",
        "model": "qwen3.5:4b",
        "ragflow": "yes",
    }
    result = client.post("/api/ask", data=data, headers=headers).json
    assert result["warnings"] == ["Plan unavailable"] and result["rows"]
    assert gpt.call_args.args[1] == "selected"
    assert client.post("/api/ask", data=data).status_code == 400
    assert (
        client.post(
            "/api/ask", data={**data, "provider": "qwen"}, headers=headers
        ).status_code
        == 400
    )
    local.assert_not_called()
    other.assert_not_called()
    extra.assert_not_called()


def test_claude_uses_only_request_key(client, monkeypatch):
    from research import claude, chatgpt

    post = Mock()
    post.return_value.status_code = 200
    post.return_value.json.return_value = {
        "stop_reason": "end_turn",
        "content": [
            {
                "type": "text",
                "text": '{"claims":[{"text":"Finding","id":1},{"text":"Bad","id":99}]}',
            }
        ],
    }
    monkeypatch.setattr(claude.requests.Session, "post", post)
    monkeypatch.setattr(chatgpt, "connections", {})
    fake = "sk-ant-" + "x" * 20
    key = client.post("/api/search", data={"sample": "1"}).json["id"]
    data = {
        "id": key,
        "provider": "claude",
        "question": "What errors?",
        "api_key": fake,
    }
    assert client.post("/api/ask", json=data).status_code == 400
    data["consent"] = "yes"
    assert client.post("/api/ask", json={**data, "provider": "key"}).status_code == 400
    assert (
        client.post("/api/ask", json={**data, "api_key": "sk-" + "a" * 25}).status_code
        == 400
    )
    post.assert_not_called()
    reply = client.post("/api/ask", json=data)
    assert reply.json["claims"] == [["Finding", 1]]
    assert post.call_args.args[0] == "https://api.anthropic.com/v1/messages"
    assert not post.call_args.kwargs["allow_redirects"]
    assert post.call_args.kwargs["headers"]["x-api-key"] == fake
    assert fake not in reply.text + str(post.call_args.kwargs["json"])
    assert not chatgpt.connections
