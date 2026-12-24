"""Opt-in, read-only Zotero Desktop and CSL JSON support for the local preview."""

import hashlib
import json
import re
from copy import deepcopy
from urllib.parse import urlsplit

import requests

from .discovery import similarity
from .engine import Paper, extract, normalize, words

BASE = "http://127.0.0.1:23119/api/users/0/items"
TYPES = {
    "journalArticle",
    "conferencePaper",
    "preprint",
    "bookSection",
    "report",
    "thesis",
    "article-journal",
    "article",
    "paper-conference",
    "chapter",
    "manuscript",
}
KEY = re.compile(r"[A-Z0-9]{8}")


class LibraryError(ValueError):
    """An actionable local-library error."""


def read_local(session, path="", **params):
    try:
        response = session.get(
            BASE + path, params=params, timeout=(1, 5), allow_redirects=False
        )
        if response.status_code == 403:
            raise LibraryError(
                "Enable local communication in Zotero → Settings → Advanced."
            )
        if response.status_code != 200:
            raise LibraryError(
                f"Zotero returned HTTP {response.status_code} for {path or 'items'}."
            )
        body = response.json()
        if path.endswith("/fulltext"):
            if not isinstance(body, dict) or not isinstance(body.get("content"), str):
                raise LibraryError("Zotero returned no indexed text.")
        elif not isinstance(body, list) or any(
            not isinstance(item, dict) or not isinstance(item.get("data"), dict)
            for item in body
        ):
            raise LibraryError("Unexpected response from Zotero Desktop.")
        return body
    except (requests.RequestException, ValueError) as exc:
        if isinstance(exc, LibraryError):
            raise
        raise LibraryError(
            "Could not read Zotero Desktop. Open Zotero and enable local communication, or use a CSL JSON export."
        ) from exc


def parse_export(raw):
    if not raw or len(raw) > 10_000_000:
        raise LibraryError("Choose a non-empty CSL JSON file under 10 MB.")
    try:
        rows = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise LibraryError(
            "Invalid JSON. In Zotero choose Export Items → CSL JSON."
        ) from exc
    if not isinstance(rows, list) or not all(
        isinstance(r, dict) and isinstance(r.get("type"), str) for r in rows
    ):
        raise LibraryError("Expected a Zotero CSL JSON array of references.")
    return rows


def clean(text):
    return " ".join(text.split()) if isinstance(text, str) else ""


def identifier(row):
    try:
        return normalize(
            clean(row.get("DOI")) or clean(row.get("URL") or row.get("url"))
        )
    except ValueError:
        return ""


def authors(row):
    result = []
    for a in row.get("author") or row.get("creators") or []:
        if not isinstance(a, dict) or a.get("creatorType", "author") != "author":
            continue
        name = clean(a.get("literal") or a.get("name")) or " ".join(
            filter(
                None,
                [
                    clean(a.get("given") or a.get("firstName")),
                    clean(a.get("family") or a.get("lastName")),
                ],
            )
        )
        if name:
            result.append(name)
    return result


def indexed_text(session, key):
    """Read only indexed text for one PDF, never the file or a file:// URL."""
    children = read_local(session, f"/{key}/children", itemType="attachment", limit=10)
    for child in children:
        attachment = child.get("key", "")
        if (
            KEY.fullmatch(attachment)
            and child.get("data", {}).get("contentType") == "application/pdf"
        ):
            raw = read_local(session, f"/{attachment}/fulltext")
            text = raw.get("content", "")
            if text:
                body = re.split(
                    r"(?im)^\s*(?:references|bibliography)\s*$", text[:300000]
                )[0]
                return [("Zotero PDF", clean(body))]
    return []


def desktop_rows(session, review, alias):
    """Search for the dataset, its alias and up to five top-ranked article DOIs."""
    queries = [review.doi, alias, review.title] + [p.doi for p in review.papers[:5]]
    found = {}
    parents = set()
    for q in dict.fromkeys(filter(None, queries)):
        for obj in read_local(session, q=q, qmode="everything", limit=40):
            row = obj.get("data", {})
            key = obj.get("key", "")
            if row.get("itemType") == "attachment" and KEY.fullmatch(
                row.get("parentItem", "")
            ):
                parents.add(row["parentItem"])
            elif row.get("itemType") in TYPES and KEY.fullmatch(key):
                found[key] = row
    missing = sorted(parents - found.keys())[:30]
    if missing:
        for obj in read_local(session, itemKey=",".join(missing), limit=30):
            if obj.get("key") in missing:
                found[obj["key"]] = obj["data"]
    return list(found.items())


def enrich(review, alias="", *, raw=None, pdfs=False):
    """Merge local matches after public discovery. Never send library fields to search providers."""
    result = deepcopy(review)
    title_index = {" ".join(words(p.title)): p for p in result.papers}
    doi_index = {p.doi: p for p in result.papers if p.doi}
    existing = len(result.papers)
    source = "Zotero Desktop" if raw is None else "Zotero CSL"
    matched = set()
    attempted = read = 0
    with requests.Session() as session:
        session.trust_env = False
        rows = (
            desktop_rows(session, result, alias)
            if raw is None
            else [("", r) for r in parse_export(raw)]
        )
        for key, row in rows:
            title = clean(row.get("title"))
            doi = identifier(row)
            if (
                not title
                or (doi and doi == review.doi)
                or row.get("itemType", row.get("type")) not in TYPES
            ):
                continue
            normalized = " ".join(words(title))
            p = doi_index.get(doi) or title_index.get(normalized)
            if p and p.doi and doi and p.doi != doi:
                p = None
            abstract = clean(row.get("abstractNote") or row.get("abstract"))
            sections = []
            if pdfs and key and attempted < 6:
                attempted += 1
                try:
                    sections = indexed_text(session, key)
                    read += bool(sections)
                except LibraryError:
                    pass
            text = " ".join([title, abstract] + [t for _, t in sections])
            anchors = [result.doi, result.title, alias.strip()]
            explicit = any(
                re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", text, re.I)
                for a in anchors
                if a
            )
            common, score = similarity(result.title, title)
            if not p and not explicit and not (common >= 3 and score >= 0.60):
                continue
            if not p:
                year = re.search(
                    r"\b(?:19|20)\d\d\b", str(row.get("issued") or row.get("date", ""))
                )
                local_id = (
                    key or hashlib.sha256((doi or normalized).encode()).hexdigest()[:16]
                )
                p = Paper(
                    title,
                    doi,
                    "local-" + local_id,
                    int(year[0]) if year else None,
                    authors(row),
                    abstract,
                )
                url = clean(row.get("URL") or row.get("url"))
                try:
                    valid_url = (
                        url.startswith(("https://", "http://"))
                        and urlsplit(url).hostname
                    )
                except ValueError:
                    valid_url = False
                if valid_url:
                    p.library_url = url
                p.ris_type = {
                    "journalArticle": "JOUR",
                    "article-journal": "JOUR",
                    "conferencePaper": "CONF",
                    "paper-conference": "CONF",
                    "report": "RPRT",
                    "thesis": "THES",
                    "bookSection": "CHAP",
                    "chapter": "CHAP",
                }.get(row.get("itemType", row.get("type")), "GEN")
                result.papers.append(p)
                title_index[normalized] = p
            if doi:
                p.doi = doi
                doi_index[doi] = p
            for tag, field_value in {
                "JO": row.get("container-title") or row.get("publicationTitle"),
                "VL": row.get("volume"),
                "IS": row.get("issue"),
                "SP": row.get("page") or row.get("pages"),
            }.items():
                if isinstance(field_value, (str, int)) and field_value:
                    p.citation_fields.setdefault(tag, str(field_value))
            matched.add(p.doi or p.wid)
            p.reasons.add(source)
            p.reasons.add(
                "Dataset term match" if explicit else "Matching publication metadata"
            )
            if key:
                p.zotero_key = key
            p.authors = p.authors or authors(row)
            if not p.abstract and abstract:
                p.abstract = abstract
                p.source = "Zotero abstract"
            if not p.abstract and not sections and not p.evidence:
                p.source = "Metadata only"
            if abstract and abstract != p.abstract:
                sections.append(("Zotero abstract", abstract))
            # Preserve public evidence and add local excerpts without resetting it.
            candidate = deepcopy(p)
            if abstract and abstract == p.abstract:
                sections.insert(0, ("Zotero abstract", abstract))
            candidate.abstract = ""
            candidate.evidence = {}
            candidate.use = ""
            extract(candidate, result, sections, alias)
            p.use = p.use or candidate.use
            p.passages = list(dict.fromkeys(p.passages + candidate.passages))
            for label, items in candidate.evidence.items():
                p.evidence[label] = list(
                    dict.fromkeys(p.evidence.get(label, []) + items)
                )
            if any(label == "Zotero PDF" for label, _ in sections):
                p.source = (p.source + " + " if p.abstract else "") + "Zotero PDF"
    result.trace.append(
        f"{source} · {len(matched)} matched, {len(result.papers) - existing} added, {read} indexed PDFs read"
    )
    if attempted > read:
        result.warnings.append(
            f"{attempted - read} Zotero items had no available indexed PDF text"
        )
    result.papers.sort(key=lambda p: (not p.original, not p.use))
    return result


def ris(papers):
    """Return UTF-8 RIS records for selected references without article text or notes."""
    lines = []
    for p in papers:
        lines.extend(["TY  - " + p.ris_type, "TI  - " + clean(p.title)])
        lines.extend("AU  - " + clean(a) for a in p.authors)
        for tag, value in p.citation_fields.items():
            lines.append(f"{tag}  - " + clean(value))
        if p.year:
            lines.append(f"PY  - {p.year}")
        if p.doi:
            lines.append("DO  - " + clean(p.doi))
        if p.url:
            lines.append("UR  - " + clean(p.url))
        lines.extend(["ER  - ", ""])
    return "\r\n".join(lines)
