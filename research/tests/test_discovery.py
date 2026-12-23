"""Regression cases for missing registries, weak matches and provider outages."""

from unittest.mock import Mock

import pytest
import requests

from research import discovery as d
from research import engine as e
from research.tests.test_engine import work

ROAD = "10.12072/ncdc.dprsc.db6686.2024"
DESCRIPTION = "10.11922/11-6035.ncdc.2025.0043.zh"
EARLIER = "10.3390/rs16193727"
TITLE = "AI-Ready Standardized Image Dataset for Road Surface Conditions"
PAPER = "A dataset of AI-Ready standardized images for road surface conditions"
# Synthetic passages stand in for abstracts. No live search results are injected into the app.
TEXT = "We present a dataset covering six road categories. It contains 9000 images of different road surface conditions from highway cameras."


def missing():
    response = requests.Response()
    response.status_code = 404
    response.raise_for_status()


def test_missing_both_registries(monkeypatch):
    original = dict(
        work(10, PAPER, TEXT), doi=DESCRIPTION, referenced_works=["W12", "W11"]
    )
    related = dict(
        work(
            11,
            "Recognizing icy road surfaces",
            "We evaluate road surface conditions in winter.",
        ),
        doi=EARLIER,
    )
    noise = work(
        12, "A vision transformer", "An architecture for generic object recognition."
    )
    citing = work(13, "Survey", "A general review without experiments.")

    def api(url, **params):
        if url == d.CROSSREF:
            return {
                "message": {
                    "items": [
                        {
                            "type": "journal-article",
                            "DOI": DESCRIPTION.upper(),
                            "title": [PAPER],
                        }
                    ]
                }
            }
        if url != e.OA:
            missing()
        if params.get("search") == '"' + ROAD + '"':
            return {"results": [original]}
        return {
            "results": {
                "openalex:W11|W12": [noise, related],
                "cites:W10": [citing],
            }.get(
                params.get("filter"), [work(14, "Road surface conditions forecast", "")]
            )
        }

    monkeypatch.setattr(e, "read_json", api)
    monkeypatch.setattr(e, "science_metadata", lambda doi: (TITLE, TEXT))
    r = e.search(f"[https://doi.org/{ROAD}](https://doi.org/{ROAD})")
    assert [p.doi for p in r.papers] == [DESCRIPTION, EARLIER, "10.1234/13"]
    assert r.papers[0].original and "Crossref title" in r.papers[0].reasons
    assert r.papers[1].status == "Related reference · use unverified"
    assert r.papers[2].status == "Citation only"
    assert not any(p.use for p in r.papers)
    assert "9000" in e.retrieve(r, "How many images?")[0][3]


def test_missing_metadata_still_searches_text(monkeypatch):
    def api(url, **params):
        if url == e.OA and params.get("search") == '"' + ROAD + '"':
            return {"results": [work(1, "A study of road conditions", "")]}
        missing()

    monkeypatch.setattr(e, "read_json", api)
    monkeypatch.setattr(e, "science_metadata", lambda doi: None)
    r = e.search(ROAD)
    assert len(r.papers) == 1 and not r.papers[0].original
    assert r.warnings


def test_crossref_only(monkeypatch):
    def api(url, **params):
        if url == d.CROSSREF:
            if "filter" in params:
                return {
                    "message": {
                        "items": [
                            {
                                "type": "journal-article",
                                "title": ["AI-ready road surface conditions"],
                                "DOI": EARLIER,
                            }
                        ]
                    }
                }
            return {
                "message": {
                    "items": [
                        {
                            "type": "journal-article",
                            "DOI": DESCRIPTION,
                            "title": [PAPER],
                            "reference": [{"DOI": EARLIER}],
                        }
                    ]
                }
            }
        raise requests.Timeout()

    monkeypatch.setattr(e, "read_json", api)
    monkeypatch.setattr(e, "science_metadata", lambda doi: (TITLE, ""))
    r = e.search(ROAD)
    assert [p.doi for p in r.papers] == [DESCRIPTION, EARLIER]
    assert not r.papers[0].original and r.warnings


def test_mirror_doi_must_agree(monkeypatch):
    response = Mock(
        content=b'<title>Unrelated title</title><meta name="dc.identifier" content="10.1234/other">'
    )
    monkeypatch.setattr(d.requests, "get", Mock(return_value=response))
    assert d.science_metadata(ROAD) is None


@pytest.mark.parametrize(
    "text",
    [
        "We never trained on DEMO-1 because it was unavailable.",
        "Unlike DEMO-1, we used a separate test cohort.",
        "DEMO-1 was listed in the bibliography without experiments.",
    ],
)
def test_negated_or_incidental_mentions(text):
    p = e.Paper("Title", "10.1234/abc", "W1", 2025, [], text)
    e.extract(p, e.Review(ROAD, TITLE, []), alias="DEMO-1")
    assert not p.use


def test_evidence_scoring():
    a, b = d.bm25(
        "sensor resolution",
        ["The sensor has a spatial resolution of 3 m.", "Sensor data."],
    )
    assert a > b
    assert d.bm25("xyz", ["different topic"]) == [0]
