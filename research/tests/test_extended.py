"""Offline fixtures for research sources, local PDF attribution and rank fusion."""

from unittest.mock import Mock

import pytest
import requests

from research import documents, engine
from research import providers as api
from research.tests.test_engine import work


def response(monkeypatch, data):
    r = Mock()
    r.json.return_value = data
    get = Mock(return_value=r)
    monkeypatch.setattr(requests, "get", get)
    return get


def test_scholix_direction_and_target(monkeypatch):
    dataset = {
        "Type": "dataset",
        "Identifier": [{"IDScheme": "doi", "ID": engine.SAMPLE}],
    }
    article = {
        "Type": "publication",
        "Title": "Example",
        "Identifier": [{"IDScheme": "DOI", "ID": "10.1234/ABC"}],
    }
    link = {
        "source": article,
        "target": dataset,
        "RelationshipType": {"SubType": "cites"},
    }
    get = response(monkeypatch, {"result": [link, dict(link, target=article)]})
    (row,) = api.scholix(engine.SAMPLE, "target")
    assert row["doi"] == "10.1234/abc" and row["relation"] == "Paper → cites → dataset"
    assert get.call_args.kwargs["params"] == {"targetPid": engine.SAMPLE}
    assert not api.scholix(engine.SAMPLE, "source")


def test_recommendation_adapter(monkeypatch):
    get = response(
        monkeypatch,
        {
            "recommendedPapers": [
                {"externalIds": {"DOI": "10.1234/abc"}, "title": "Title"},
                {"title": "No DOI"},
            ]
        },
    )
    monkeypatch.setenv("S2_API_KEY", "demo")
    (row,) = api.recommendations("10.1234/seed")
    assert row["doi"] == "10.1234/abc"
    assert get.call_args.kwargs["headers"] == {"x-api-key": "demo"}


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://example.org/file.pdf", "https://example.org/file.pdf"),
        ("file:///tmp/path", ""),
        ("javascript:void(0)", ""),
    ],
)
def test_unpaywall(monkeypatch, url, expected):
    get = response(
        monkeypatch,
        {"doi": "10.1234/abc", "is_oa": True, "best_oa_location": {"url_for_pdf": url}},
    )
    assert api.open_access("10.1234/abc", "researcher@example.org") == expected
    assert get.call_args.kwargs["params"] == {"email": "researcher@example.org"}
    assert not get.call_args.kwargs["allow_redirects"]


def test_public_discovery_and_privacy(monkeypatch):
    origin = work(2, "Dataset for forest fire detection", "We collected 300 images.")

    def lookup(url, **params):
        if "datacite" in url:
            return {
                "data": {
                    "attributes": {
                        "titles": [{"title": origin["title"]}],
                        "creators": [{"name": "Alice Smith"}],
                    }
                }
            }
        if url == engine.OA:
            return {"results": [origin]} if "search" in params else {"results": []}
        if url.startswith(engine.OA):
            return {"id": "https://openalex.org/W1"}
        return {"message": {"items": []}}

    monkeypatch.setattr(engine, "read_json", lookup)
    monkeypatch.setattr(api, "scholix", lambda doi, side: [])
    recommend = Mock(
        return_value=[
            work(3, "Forest fire detection", "A topical match."),
            work(4, "Astronomy", "Unrelated."),
        ]
    )
    monkeypatch.setattr(api, "recommendations", recommend)
    access = Mock(side_effect=requests.Timeout())
    monkeypatch.setattr(api, "open_access", access)
    r = engine.search(engine.SAMPLE, expanded=True)
    assert not access.called
    assert [p.doi for p in r.papers] == ["10.1234/2", "10.1234/3"]
    assert r.papers[1].status == "Recommendation · use unverified"
    r = engine.search(engine.SAMPLE, expanded=True, email="private@example.org")
    assert access.called and r.papers and "private@example.org" not in str(r)


def test_embedding_match_without_exact_words():
    pytest.importorskip("numpy")

    def embed(texts):
        return [
            [1.0, 0.0] if "gullies" in t or "terrain" in t else [0.0, 1.0]
            for t in texts
        ]

    rows = engine.retrieve(engine.sample(), "terrain", embed)
    assert len(rows) == 1 and "gullies" in rows[0][3]


def test_pdf_match_and_page(monkeypatch):
    pypdf = pytest.importorskip("pypdf")
    review = engine.sample()
    p = review.papers[0]
    page = Mock()
    page.extract_text.return_value = (
        p.doi
        + "\nThe dataset includes 300 images in a test subset.\nReferences\nFalse positives."
    )
    monkeypatch.setattr(
        pypdf, "PdfReader", lambda _: Mock(is_encrypted=False, pages=[page])
    )
    sections = documents.pdf_sections(b"%PDF-1.4", p)
    assert "False positives" not in sections[0][1]
    documents.add_sections(p, review, sections, "")
    assert any("PDF p. 1" in t for t in p.evidence["Specifications"])
    page.extract_text.return_value = "A different paper."
    with pytest.raises(ValueError, match="match"):
        documents.pdf_sections(b"%PDF-1.4", p)
