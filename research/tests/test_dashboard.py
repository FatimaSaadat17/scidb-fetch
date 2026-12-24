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
