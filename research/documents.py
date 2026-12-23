"""Add locally provided paper passages to the current session."""

import re
from copy import deepcopy
from io import BytesIO

from .engine import extract, words


def pdf_sections(raw, paper):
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
