"""Independent discovery sources and interpretable relevance signals."""

import re
from html import unescape
from html.parser import HTMLParser
from urllib.parse import quote

import requests

CROSSREF = "https://api.crossref.org/works"
STOP = set(
    "a an and at by data dataset datasets for from in of on the to with study based using research analysis".split()
)


def terms(text):
    """Ignore generic metadata words and years when comparing titles."""
    return {
        token.rstrip("s")
        for token in re.findall(r"[^\W_]+", text.casefold())
        if len(token) > 1 and token not in STOP and not token.isnumeric()
    }


def similarity(left, right):
    a, b = terms(left), terms(right)
    return len(a & b), len(a & b) / max(1, len(a | b))


def text_match(left, right):
    """Coverage of the shorter description by shared five-word sequences."""

    def shingles(text):
        tokens = re.findall(r"[^\W_]+", text.casefold())[:1500]
        return {tuple(tokens[i : i + 5]) for i in range(len(tokens) - 4)}

    a, b = shingles(left), shingles(right)
    return len(a & b) / max(20, min(len(a), len(b)))


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            values = dict(attrs)
            self.meta[(values.get("name") or "").lower()] = values.get("content") or ""

    def handle_data(self, text):
        if self.in_title:
            self.title += text

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False


def science_metadata(doi):
    """Use the public ScienceDB DOI mirror only if its own identifier agrees."""
    url = "https://www.scidb.cn/doi/" + quote(doi, safe="/")
    response = requests.get(url, timeout=(4, 12))
    response.raise_for_status()
    head = Head()
    head.feed(response.content[:150000].decode("utf-8", "replace"))
    if (
        head.meta.get("dc.identifier", "").strip().lower() != doi
        or not head.title.strip()
    ):
        return None
    return head.title.strip(), head.meta.get("description", "")


def crossref_paper(row):
    """Map Crossref article fields to the subset used by the candidate pool."""
    if row.get("type") not in {
        "journal-article",
        "proceedings-article",
        "posted-content",
        "book-chapter",
        "report",
        "dissertation",
    }:
        return None
    doi = row.get("DOI", "").lower()
    if not doi or not row.get("title"):
        return None

    def clean(text):
        return " ".join(unescape(re.sub("<[^>]*>", " ", text)).split())

    names = [
        " ".join(filter(None, [a.get("given"), a.get("family")]))
        for a in row.get("author", [])
        if a.get("family")
    ]
    dates = (row.get("published") or {}).get("date-parts") or [[]]
    return {
        "doi": doi,
        "type": "article",
        "title": clean(row["title"][0]),
        "abstract": clean(row.get("abstract") or ""),
        "publication_year": next(iter(dates[0]), None),
        "authorships": [{"author": {"display_name": name}} for name in names],
        "references": [
            ref["DOI"].lower() for ref in row.get("reference", []) if ref.get("DOI")
        ],
    }


def bm25(query, passages):
    """Score passages with BM25, k1=1.2, b=0.75 and positive smoothed IDF."""
    import math
    from collections import Counter

    docs = [Counter(terms_and_counts(p)) for p in passages]
    if not docs:
        return []
    mean = sum(sum(doc.values()) for doc in docs) / len(docs) or 1
    weights = {}
    for term in set(terms_and_counts(query)):
        df = sum(term in doc for doc in docs)
        weights[term] = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
    return [
        sum(
            weight
            * doc[t]
            * 2.2
            / (doc[t] + 1.2 * (0.25 + 0.75 * sum(doc.values()) / mean))
            for t, weight in weights.items()
            if t in doc
        )
        for doc in docs
    ]


def terms_and_counts(text):
    stop = STOP | set(
        "what is are were which how many did does do who this that reported paper show about it have has was".split()
    )
    return [
        t.rstrip("s") for t in re.findall(r"[^\W_]+", text.lower()) if t not in stop
    ]
