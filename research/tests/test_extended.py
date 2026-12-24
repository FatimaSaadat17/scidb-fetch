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


def test_limitations_from_full_text_after_abstract_use(monkeypatch):
    article = work(8, "Model", "We used RiverSet for evaluation.")

    def lookup(url, **params):
        if url == engine.PMC + "/search":
            assert 'DOI:"10.1234/8"' in params["query"]
            return {"resultList": {"result": [{"doi": "10.1234/8", "pmcid": "PMC987"}]}}
        return {"results": [article]} if url == engine.OA else {}

    monkeypatch.setattr(engine, "read_json", lookup)

    def text(pmcid):
        assert pmcid == "PMC987"
        return [
            (
                "Discussion",
                "RiverSet contains 48 images. We used ten folds. However, its small sample size may limit generalization.",
            ),
            ("Study limitations", "Participants came from a single center."),
            ("Discussion", "RiverSet had no significant class imbalance."),
        ]

    monkeypatch.setattr(engine, "full_text", text)
    review = engine.search("RiverSet", expanded=True)
    paper = review.papers[0]
    assert paper.use
    direct = paper.evidence["Reported limits and errors"]
    assert (
        len(direct) == 1
        and "small sample size" in direct[0]
        and "RiverSet" in direct[0]
    )
    assert "single center" in paper.evidence[engine.STUDY_LIMITS][0]
    assert any(
        group == engine.STUDY_LIMITS
        for _, _, group, _ in engine.retrieve(review, "What limitations were reported?")
    )


def test_no_false_limitations():
    review = engine.Review("", "RiverSet", [])
    paper = engine.Paper(
        "Study",
        "",
        "",
        None,
        [],
        "We evaluated on RiverSet. We found no errors. Another dataset had class imbalance. On RiverSet we tested a safety-biased model.",
    )
    engine.extract(paper, review)
    assert paper.use
    assert not any(paper.evidence.values())


def test_attached_pdf_study_caveats():
    review = engine.Review("", "RiverSet", [])
    paper = engine.Paper("Study", "", "", None, [], "We trained on RiverSet.")
    engine.extract(paper, review)
    documents.add_sections(
        paper, review, [("PDF p. 8", "Our analysis was limited by a small cohort.")], ""
    )
    assert "PDF p. 8" in paper.evidence[engine.STUDY_LIMITS][0]
    assert not paper.evidence["Reported limits and errors"]


def test_namespaced_full_text_keeps_section_context(monkeypatch):
    body = b'<article xmlns="urn:test"><body><sec><title>Limitations</title><sec><p>Only a single center was included.</p></sec></sec></body><back><p>Skip this.</p></back></article>'
    monkeypatch.setattr(requests, "get", Mock(return_value=Mock(content=body)))
    assert engine.full_text("PMC123") == [
        ("Limitations", "Only a single center was included.")
    ]
