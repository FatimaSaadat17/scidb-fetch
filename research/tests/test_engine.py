from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from research import engine as e


def work(i, title, text):
    return {
        "id": f"https://openalex.org/W{i}",
        "title": title,
        "type": "article",
        "doi": f"https://doi.org/10.1234/{i}",
        "authorships": [{"author": {"display_name": "Alice Smith"}}],
        "abstract_inverted_index": {
            w: [k for k, t in enumerate(text.split()) if t == w] for w in text.split()
        },
    }


def test_registry_and_snowball(monkeypatch):
    original = work(2, "A data paper", "We collected 400 images at three sites.")
    other = work(
        3,
        "Application",
        "We trained on DEMO-1 images. We observed serious class imbalance.",
    )
    citation = work(4, "Survey", "Earlier work mentions DEMO-1 without experiments.")

    def api(url, **params):
        if "datacite" in url:
            return {
                "data": {
                    "attributes": {
                        "titles": [{"title": "Our dataset"}],
                        "creators": [],
                        "relatedIdentifiers": [
                            {
                                "relatedIdentifierType": "DOI",
                                "relatedIdentifier": "10.1234/2",
                                "relationType": "IsDescribedBy",
                            }
                        ],
                    }
                }
            }
        if url != e.OA:
            return {"id": "https://openalex.org/W1"}
        return {
            "results": {
                "doi:10.1234/2": [original],
                "cites:W1": [citation],
                "cites:W2": [other, citation],
            }.get(params.get("filter"), [])
        }

    monkeypatch.setattr(e, "read_json", api)
    review = e.search(e.SAMPLE, alias="DEMO-1")
    a, b, c = review.papers
    assert a.original == "Registry description paper"
    assert "400 images" in a.evidence["Specifications"][0]
    assert b.use and "imbalance" in b.evidence["Reported limits and errors"][0]
    assert not c.use and c.status == "Citation only"
    assert b.url in e.export(review, [b]) and c.url not in e.export(review, [b])


def test_title_fallback(monkeypatch):
    article = work(
        2, "A dataset for clustered landslides", "The dataset includes 450 examples."
    )

    def api(url, **params):
        if "datacite" in url:
            raise requests.Timeout
        if url != e.OA:
            return work(1, "Dataset of clustered landslides", "")
        return {"results": [article] if "search" in params else []}

    monkeypatch.setattr(e, "read_json", api)
    r = e.search(e.SAMPLE)
    assert r.warnings and r.papers[0].original == "Likely original paper"


def test_fulltext(monkeypatch):
    resp = Mock(
        content=b"<article><body><sec><title>Methods</title><p>Used <b>data</b>.</p></sec></body><ref-list><p>ignore</p></ref-list></article>"
    )
    monkeypatch.setattr(e.requests, "get", Mock(return_value=resp))
    assert e.full_text("PMC123") == [("Methods", "Used data.")]


def test_local_model_guards(monkeypatch):
    r = e.sample()
    rows = e.retrieve(r, "What errors were reported?")
    assert "45 false positives" in rows[0][3]
    monkeypatch.setattr(
        e,
        "local_json",
        lambda *args: {
            "terms": ["gullies", "bad"],
            "claims": [{"id": 1, "text": "finding"}, {"id": 999, "text": "bad"}],
        },
    )
    assert e.plan(r, "Errors?", "test") == "gullies"
    assert e.synthesize("Errors?", rows, "test") == [("finding", 1)]
    assert e.retrieve(r, "astrophysics") == []


def test_inputs():
    assert e.normalize("https://zenodo.org/records/123") == "10.5281/zenodo.123"
    assert e.normalize("https://doi.org/" + e.SAMPLE) == e.SAMPLE
    with pytest.raises(ValueError):
        e.normalize("http://localhost/")


def test_ui(monkeypatch):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    assert not app.exception and app.checkbox[0].value
    app.toggle[-1].set_value(False)  # Keep the UI smoke test offline.
    app.button[-1].click().run()
    assert not app.exception and any("45 false" in el.value for el in app.text)
    monkeypatch.setattr(e, "search", lambda *args: e.sample())
    app.button[0].click().run()
    assert not app.exception and app.metric[0].label == "Papers shown"
