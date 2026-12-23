"""Zotero tests use synthetic records and never contact a researcher's library."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from research import engine as e
from research import zotero as z


def test_csl_merge_and_evidence(monkeypatch):
    monkeypatch.setattr(
        requests.Session,
        "request",
        lambda *a, **kw: pytest.fail("Unexpected network request"),
    )
    r = e.sample()
    paper = r.papers[0]
    record = {
        "type": "article-journal",
        "title": "Independent evaluation",
        "DOI": "10.1234/STUDY",
        "issued": {"date-parts": [[2025]]},
        "author": [{"given": "Anne", "family": "Example"}],
        "abstract": "We trained on RCLD to predict landslides. We observed class imbalance in this dataset.",
    }
    rows = [
        record,
        record,
        {
            "title": "Another title",
            "type": "article-journal",
            "DOI": "https://doi.org/" + paper.doi,
        },
        {"type": "article-journal", "title": "Unrelated"},
    ]
    result = z.enrich(r, "RCLD", raw=json.dumps(rows).encode())
    assert len(r.papers) == 1 and len(result.papers) == 2
    assert result.papers[0].evidence == paper.evidence
    p = result.papers[1]
    assert (
        p.year == 2025
        and p.use.startswith("Zotero abstract")
        and p.authors == ["Anne Example"]
    )
    assert "imbalance" in p.evidence["Reported limits and errors"][0]
    assert "Zotero CSL" in p.reasons and p.doi == "10.1234/study"
    output = z.ris([p])
    assert "TY  - JOUR" in output and "DO  - 10.1234/study" in output
    assert "imbalance" not in output and paper.doi not in output


def response(data):
    obj = Mock(status_code=200)
    obj.json.return_value = data
    return obj


def test_attachment_hit_and_text_opt_in(monkeypatch):
    child = {
        "key": "ATTACH01",
        "data": {
            "parentItem": "PARENT01",
            "itemType": "attachment",
            "contentType": "application/pdf",
        },
    }
    parent = {
        "key": "PARENT01",
        "data": {"itemType": "journalArticle", "title": "Image study"},
    }
    calls = []

    def get(self, url, **params):
        assert self.trust_env is False and params["allow_redirects"] is False
        assert url.startswith(z.BASE)
        calls.append(url)
        if url.endswith("/fulltext"):
            return response(
                {
                    "content": "We tested on RCLD using the standard protocol. We observed bias in the samples.\nReferences\nWe trained on RCLD and observed 300 errors."
                }
            )
        if "itemKey" in params["params"]:
            return response([parent])
        return response([child])

    monkeypatch.setattr(requests.Session, "get", get)
    r = e.Review(e.SAMPLE, e.SAMPLE, [])
    assert not z.enrich(r, "RCLD").papers
    assert all(url == z.BASE for url in calls)
    (p,) = z.enrich(r, "RCLD", pdfs=True).papers
    assert p.zotero_key == "PARENT01" and not p.url
    assert p.use.startswith("Zotero PDF")
    findings = str(p.evidence)
    assert "bias" in findings and "300 errors" not in findings


def test_bibliography_is_not_experimental_use():
    rows = [
        {
            "type": "article-journal",
            "title": "Survey",
            "abstract": "Bibliography entry for RCLD. No experiments were carried out.",
        }
    ]
    (p,) = z.enrich(
        e.Review(e.SAMPLE, e.SAMPLE, []), "RCLD", raw=json.dumps(rows)
    ).papers
    assert not p.use


@pytest.mark.parametrize("raw", [b"{}", b"invalid", b'[{"itemType":"journalArticle"}]'])
def test_file_errors(raw):
    with pytest.raises(z.LibraryError):
        z.parse_export(raw)


@pytest.mark.parametrize("status", [302, 403, 500])
def test_desktop_errors(monkeypatch, status):
    monkeypatch.setattr(
        requests.Session, "get", Mock(return_value=Mock(status_code=status))
    )
    with pytest.raises(z.LibraryError):
        z.enrich(e.sample())


def test_library_only_gui(monkeypatch):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    monkeypatch.setattr(
        e, "search", lambda *a: pytest.fail("Public lookup should be skipped")
    )
    monkeypatch.setattr(
        z,
        "desktop_rows",
        lambda *a: [
            (
                "PARENT01",
                {"itemType": "journalArticle", "title": "Study of RCLD images"},
            )
        ],
    )
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    app.text_input[1].set_value("RCLD")
    app.selectbox[0].select("Zotero Desktop")
    app.toggle[0].set_value(True)
    app.button[0].click().run()
    assert not app.exception and app.checkbox[0].label == "Study of RCLD images"
    assert any("1 added" in msg.value for msg in app.info)
