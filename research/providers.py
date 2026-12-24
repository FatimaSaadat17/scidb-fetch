"""Public research services. Only public identifiers go into provider requests."""

import os
import re
from urllib.parse import quote, urlsplit

import requests

SCHOLIX = "https://api.scholexplorer.openaire.eu/v3/Links"
S2 = "https://api.semanticscholar.org/recommendations/v1/papers/forpaper/DOI:"
UNPAYWALL = "https://api.unpaywall.org/v2/"


def _doi(value):
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", (value or "").lower().strip())
    return value if re.fullmatch(r"10\.\d{4,9}/[^\s?#]+", value) else ""


def _identifiers(node):
    return {
        _doi(i.get("ID"))
        for i in node.get("Identifier") or []
        if (i.get("IDScheme") or "").lower() == "doi"
    } - {""}


def _paper(doi, title, year, names, abstract=""):
    return {
        "doi": doi,
        "title": title,
        "publication_year": year,
        "type": "article",
        "authorships": [{"author": {"display_name": n}} for n in names if n],
        "abstract": abstract or "",
    }


def scholix(doi, side):
    """Read both directions separately and retain the actual relationship."""
    if side not in {"source", "target"}:
        raise ValueError("Invalid Scholix direction")
    other = "target" if side == "source" else "source"
    r = requests.get(SCHOLIX, params={side + "Pid": doi}, timeout=(4, 10))
    r.raise_for_status()
    papers = []
    for link in r.json()["result"]:
        node = link[other]
        if (
            doi not in _identifiers(link[side])
            or node.get("Type", "").lower() != "publication"
        ):
            continue
        ids = sorted(_identifiers(node) - {doi})
        if not ids or not node.get("Title"):
            continue
        year = str(node.get("PublicationDate"))[:4]
        paper = _paper(
            ids[0],
            node["Title"],
            int(year) if year.isdigit() else None,
            [a.get("name") for a in node.get("Creator") or []],
        )
        relation = link.get("RelationshipType") or {}
        verb = relation.get("SubType") or relation.get("Name") or "related"
        paper["relation"] = (
            f"Paper → {verb} → dataset"
            if side == "target"
            else f"Dataset → {verb} → paper"
        )
        papers.append(paper)
    return papers


def recommendations(doi):
    """Find suggestions, without treating similarity as evidence of dataset use."""
    headers = {}
    if key := os.getenv("S2_API_KEY"):
        headers["x-api-key"] = key
    r = requests.get(
        S2 + quote(doi, safe="/"),
        params={"limit": 15, "fields": "title,year,authors,abstract,externalIds"},
        headers=headers,
        timeout=(4, 12),
        allow_redirects=False,
    )
    r.raise_for_status()
    papers = []
    for row in r.json()["recommendedPapers"]:
        pid = _doi((row.get("externalIds") or {}).get("DOI"))
        if pid and pid != doi and row.get("title"):
            papers.append(
                _paper(
                    pid,
                    row["title"],
                    row.get("year"),
                    [a.get("name") for a in row.get("authors") or []],
                    row.get("abstract"),
                )
            )
    return papers


def open_access(doi, email):
    """Return an HTTPS open-access location. Do not follow third-party links."""
    r = requests.get(
        UNPAYWALL + quote(doi, safe="/"),
        params={"email": email},
        timeout=(4, 10),
        allow_redirects=False,
    )
    r.raise_for_status()
    data = r.json()
    if not data.get("is_oa") or _doi(data.get("doi")) != doi:
        return ""
    for location in [data.get("best_oa_location"), *(data.get("oa_locations") or [])]:
        if location:
            for field in ("url_for_pdf", "url", "url_for_landing_page"):
                url = location.get(field) or ""
                parts = urlsplit(url)
                if parts.scheme == "https" and parts.hostname and not parts.username:
                    return url
    return ""


def accession_papers(payload):
    """Map Europe PMC's core records, including records without article DOIs."""
    for row in payload["resultList"]["result"]:
        pmcid = row.get("pmcid", "")
        doi = _doi(row.get("doi"))
        if not doi and not re.fullmatch(r"PMC\d+", pmcid):
            continue
        paper = _paper(
            doi,
            row.get("title"),
            row.get("pubYear"),
            [a.get("fullName") for a in row.get("authorList", {}).get("author", [])],
            re.sub(r"<[^>]*>", " ", row.get("abstractText") or ""),
        )
        paper["ids"] = {"pmcid": pmcid}
        yield paper
