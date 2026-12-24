"""Add locally provided paper passages to the current session."""

import re
from copy import deepcopy
from io import BytesIO

from .engine import extract, words


def read_pages(raw):
    from pypdf import PdfReader

    if not raw.startswith(b"%PDF-") or len(raw) > 20_000_000:
        raise ValueError("Choose a PDF under 20 MB.")
    reader = PdfReader(BytesIO(raw))
    if reader.is_encrypted:
        raise ValueError("Choose an unencrypted PDF.")
    sections = []
    for i, page in enumerate(reader.pages[:40], 1):
        text = page.extract_text() or ""
        body = re.split(
            r"(?im)^\s*(?:\d+\.?\s+)?(?:references|bibliography)\s*$", text, maxsplit=1
        )
        cleaned = " ".join(body[0].split())
        if cleaned:
            sections.append((f"PDF p. {i}", cleaned[:20000]))
        if len(body) > 1:
            break
    front = " ".join(text for _, text in sections[:2]).casefold()
    if not front:
        raise ValueError("No selectable text found. Try a PDF with OCR.")
    return sections


def pdf_sections(raw, paper):
    sections = read_pages(raw)
    front = " ".join(text for _, text in sections[:2]).casefold()
    title = " ".join(words(paper.title))
    if not (paper.doi and paper.doi.lower() in front) and not (
        title and title in " ".join(words(front))
    ):
        raise ValueError("Could not match the paper title or DOI on the opening pages.")
    return sections


def add_sections(paper, review, sections, alias):
    """Keep the original evidence and use the same conservative experiment rules."""
    candidate = deepcopy(paper)
    candidate.abstract = ""
    candidate.evidence = {}
    candidate.use = ""
    extract(candidate, review, sections, alias)
    paper.use = paper.use or candidate.use
    paper.passages = list(dict.fromkeys(paper.passages + candidate.passages))
    for label, items in candidate.evidence.items():
        paper.evidence[label] = list(
            dict.fromkeys(paper.evidence.get(label, []) + items)
        )
    if "local PDF" not in paper.source:
        paper.source += " + local PDF"


DOI = re.compile(r"\b10\.\d{4,9}/[-\w./:()+]+", re.I)
DATA_DOI = re.compile(
    r"10\.(?:5281/zenodo\.|57760/sciencedb\.|5061/dryad\.|7910/dvn/|6084/m9.figshare\.|12072/ncdc\.|17632/|24432/)",
    re.I,
)
NAMES = [
    r"\b(?:GSE\d+|PRJ[DEN][AB]\d+|SRP\d+|PXD\d+|ds\d{6}|E-MTAB-\d+)\b",
    r"\b(?:[A-Z][\w-]*\s+){0,6}[A-Z][\w-]*(?=\s+(?i:data ?set|database|corpus|benchmark)\b)",
    r"(?i:\b(?:dataset|corpus|benchmark|database)\s+(?:(?:called|named)\s+)?)[‘“\"]?([A-Z][\w-]{2,}(?: [A-Z][\w-]*){0,4})",
    r"(?i:\b(?:on|using|from|with|use|used|evaluate on|trained on)\s+(?:the )?)([A-Z][A-Z0-9_-]{2,}(?:-\w+)?)\b",
    r"\b(?:[A-Z][a-z]+(?:[A-Z][a-zA-Z0-9]+)+|[A-Z]{2,}[-_]\d+|MNIST|COCO|MIMIC-IV|Fashion-MNIST)\b",
]


def suggest(pages):
    """Return editable leads with page provenance, never a confirmed dataset."""
    hits = {}
    publication = ""
    for page, text in pages:
        for rank, pattern in enumerate([DOI, *NAMES]):
            for m in re.finditer(pattern, text):
                name = (m.group(1) if m.lastindex else m.group()).rstrip(".,)")
                name = re.sub(r"^(?:The|A|Our|This|We|Using|On) ", "", name)
                context = text[max(0, m.start() - 90) : m.end() + 90]
                if rank == 0:
                    if not DATA_DOI.match(name) and not re.search(
                        r"(?:dataset|data (?:are|is|can be)|data availability|deposited|repository|archived)\b[^.!?]{0,90}$",
                        text[max(0, m.start() - 100) : m.start()],
                        re.I,
                    ):
                        if not publication and page.endswith(" 1") and m.start() < 1500:
                            publication = name
                        continue
                elif len(name) < 3 or name.lower() in {
                    "the",
                    "our",
                    "this",
                    "data",
                    "dataset",
                    "datasets",
                    "doi",
                    "pdf",
                    "cnn",
                    "gpu",
                    "cpu",
                    "results",
                    "methods",
                    "training",
                    "test",
                }:
                    continue
                hits.setdefault(name.lower(), (rank, page, name, context))
    ordered = sorted(hits.values(), key=lambda item: item[0])
    return {
        "paper": publication if publication.lower() not in hits else "",
        "choices": [dict(page=p, name=n, context=c) for _, p, n, c in ordered[:12]],
    }
