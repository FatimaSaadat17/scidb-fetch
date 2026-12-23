"""Run with python -m streamlit run research/app.py."""

from pathlib import Path

import requests
import streamlit as st

# Streamlit runs the file as a script, both in a checkout and in the wheel.
if not __package__:
    __package__ = (
        "scidb_fetch.research"
        if Path(__file__).resolve().parents[1].name == "scidb_fetch"
        else "research"
    )

from .documents import add_sections, pdf_sections
from .engine import (
    SAMPLE,
    Review,
    export,
    normalize,
    plan,
    retrieve,
    sample,
    search,
    synthesize,
)
from .hybrid import load_model
from .zotero import LibraryError, enrich, ris

logo = Path(__file__).resolve().parents[1] / "assets/logo.png"
st.set_page_config(
    page_title="Dataset literature · scidb-fetch",
    page_icon=str(logo) if logo.is_file() else "🦋",
    layout="centered",
)
st.markdown(
    """<style>
.block-container{max-width:960px;padding-top:3rem}
[data-testid="stForm"]{padding:1rem;border-color:#b59adc}
div[data-testid="stMetricValue"]{font-size:1.8rem;color:#9761dc}
h1{letter-spacing:-.04em}
.stButton button[kind=primary],.stFormSubmitButton button{background:#7031ba;color:white;border:0}
</style>""",
    unsafe_allow_html=True,
)
brand, title = st.columns([1, 10], vertical_alignment="center")
if logo.is_file():
    brand.image(str(logo), width=62)
else:
    brand.title("🦋")
title.caption("SCIDB-FETCH   /   RESEARCH PREVIEW")
title.title("Dataset literature")
st.write(
    "Find the paper behind a dataset, inspect reported errors and build a reading list."
)
with st.form("lookup", border=True):
    left, right = st.columns([4, 1], vertical_alignment="bottom")
    value = left.text_input("Dataset DOI or Zenodo record link", value=SAMPLE)
    alias = st.text_input(
        "Other name used in papers (optional)",
        placeholder="For example, RCLD. Use a distinctive name to reduce false matches.",
    )
    with st.expander("Zotero · optional library search"):
        library = st.selectbox(
            "Include saved papers", ["Off", "Zotero Desktop", "CSL JSON file"]
        )
        st.caption(
            "Desktop requires Zotero → Settings → Advanced → Allow other applications on this computer to communicate with Zotero. Or export selected items as CSL JSON. Library content stays out of public search requests."
        )
        library_only = st.toggle(
            "Search saved papers only",
            help="Skip public providers. Searches by dataset DOI and the optional dataset name.",
        )
        pdfs = st.toggle(
            "Read indexed PDF text in Zotero Desktop",
            value=False,
            help="Checks up to six matching library items. No files are opened or modified.",
        )
        upload = st.file_uploader("CSL JSON export (only in file mode)", type=["json"])
    with st.expander("Discovery sources and open access"):
        expanded = st.toggle(
            "Include OpenAIRE links and Semantic Scholar recommendations", value=True
        )
        email = st.text_input(
            "Unpaywall contact email (optional)",
            type="password",
            help="Sent to Unpaywall with up to five public paper DOIs. Leave blank to skip. Only held in this browser session.",
        )
        st.caption(
            "Library-only searches skip all public services. Recommendations do not establish dataset use."
        )
    go = right.form_submit_button(
        "Find papers", type="primary", use_container_width=True
    )
if st.button("Load offline RCLD example", type="tertiary"):
    st.session_state.review = sample()
    st.session_state.preview = True
if go:
    st.session_state.pop("review", None)
    progress = st.empty()
    try:
        if library_only:
            if library == "Off":
                raise LibraryError(
                    "Choose Zotero Desktop or CSL JSON file for a library-only search."
                )
            doi = normalize(value)
            review = Review(
                doi, doi, [], trace=["Library only · public discovery skipped"]
            )
        else:
            review = search(value, progress.info, alias, expanded, email)
        if library != "Off":
            progress.info("Matching Zotero references")
            try:
                if library == "CSL JSON file":
                    if upload is None:
                        raise LibraryError(
                            "Choose a Zotero CSL JSON export before searching."
                        )
                    review = enrich(review, alias, raw=upload.getvalue())
                else:
                    review = enrich(review, alias, pdfs=pdfs)
            except LibraryError as exc:
                if library_only:
                    raise
                review.warnings.append(str(exc))
        st.session_state.alias = alias.strip()
        st.session_state.review = review
        st.session_state.preview = False
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        st.error(
            str(exc)
            if isinstance(exc, ValueError)
            else "Unexpected registry response. Try another dataset DOI."
        )
        st.stop()
    finally:
        progress.empty()
r = st.session_state.get("review") or sample()
preview = st.session_state.get("preview", True)
if preview:
    st.info(
        "Offline example · Curated notes from the journal abstract. Select Find papers for live results."
    )
st.subheader(r.title)
for line in r.trace:
    if line.startswith("Zotero"):
        st.info(line)
st.link_button("Open dataset ↗", "https://doi.org/" + r.doi)
if r.warnings:
    st.warning(
        "Partial search · "
        + " · ".join(dict.fromkeys(r.warnings))
        + ". See search details below."
    )
origins = [p for p in r.papers if p.original]
uses = [p for p in r.papers if p.use]
a, b, c = st.columns(3)
a.metric("Papers shown" if not preview else "Example papers", len(r.papers))
b.metric("Origin candidates", len(origins))
c.metric("Possible reuse", len(uses))
with st.expander("How these papers were found"):
    for line in r.trace:
        st.write(line)
    st.caption(
        "DOI mentions, author names and overlapping descriptions help identify the original paper. A bibliography match means the candidate cited an earlier work. A citation alone does not demonstrate reuse."
    )
if not r.papers:
    st.info(
        "No papers passed screening. Check the search details for unavailable sources. Try an alternate name or acronym, or retry later."
    )
    st.stop()


def source(p):
    st.subheader(p.title)
    st.caption(f"{p.status}  ·  {p.year or 'Year unknown'}  ·  {p.source}")
    if p.authors:
        st.text(", ".join(p.authors[:8]) + (" et al." if len(p.authors) > 8 else ""))
    st.caption(" · ".join(sorted(p.reasons)))
    if p.url:
        st.link_button("Read paper ↗", p.url)
    if p.oa_url:
        st.link_button("Open access via Unpaywall ↗", p.oa_url)


if not preview:
    with st.expander("Analyze a paper PDF locally"):
        st.caption(
            "Choose a listed paper and provide its PDF. The title or DOI must match the opening pages. Up to 40 pages of selectable text are screened. Only relevant excerpts are retained in this session."
        )
        with st.form("local_pdf", clear_on_submit=True):
            position = st.selectbox(
                "Paper", range(len(r.papers)), format_func=lambda i: r.papers[i].title
            )
            pdf = st.file_uploader("Article PDF under 20 MB", type=["pdf"])
            add_pdf = st.form_submit_button("Check PDF for evidence")
        if add_pdf and pdf:
            paper = r.papers[position]
            try:
                sections = pdf_sections(pdf.getvalue(), paper)
            except ValueError as exc:
                st.error(str(exc))
            except Exception:
                st.error(
                    "Could not parse this PDF. Check the file and the optional pypdf dependency."
                )
            else:
                add_sections(paper, r, sections, st.session_state.get("alias", ""))
                r.trace.append(
                    f"Local PDF · {len(sections)} pages with text screened for {paper.title}"
                )
                st.session_state.pdf_notice = f"Screened {len(sections)} pages with text. Check the reading list and evidence tabs."
                st.rerun()
if notice := st.session_state.pop("pdf_notice", None):
    st.success(notice)

overview, limits, reading, ask = st.tabs(
    ["Original paper", "Limitations", "Reading list", "Ask the evidence"]
)
with overview:
    if not origins:
        for candidate in r.papers:
            if candidate.status.startswith("Description candidate"):
                source(candidate)
        st.info(
            "No original paper identified with enough evidence. Review the candidates in Reading list."
        )
    for p in origins:
        source(p)
        st.markdown("#### Dataset specifications")
        for text in p.evidence.get("Specifications", []):
            st.text(text)
        if not p.evidence.get("Specifications"):
            st.caption("No specifications found in the available text.")
with limits:
    st.caption(
        "Inspect the passages in context. A study’s validation errors may not generalize to other experiments."
    )
    for p in origins + uses:
        with st.container(border=True):
            source(p)
            if p.use:
                st.text("Use evidence · " + p.use)
            for text in p.evidence["Reported limits and errors"]:
                st.text(text)
            if not p.evidence["Reported limits and errors"]:
                st.write("No explicit error or limitation passage retrieved.")
    if not uses:
        st.info(
            "No independent reuse passage found. The reading list may contain related studies with incomplete text. This does not establish that there were no limitations."
        )
with reading:
    st.write("Select papers to include in your downloadable reading list.")
    st.caption(
        "Related references are earlier papers in the candidate’s bibliography. Citation only means a later paper cited the dataset or a candidate. Neither is proof of experimental use."
    )
    chosen = []
    for p in r.papers:
        with st.container(border=True):
            if st.checkbox(
                p.title,
                value=bool(p.original or p.use),
                key=f"{preview}-{r.doi}-{p.doi or p.wid}",
            ):
                chosen.append(p)
            st.caption(
                f"{p.status} · {p.year or 'Year unknown'} · "
                + " · ".join(sorted(p.reasons))
            )
            if p.use:
                st.text(p.use)
            if p.abstract:
                with st.expander("Show abstract"):
                    st.text(p.abstract)
            if p.zotero_key:
                st.code(f"zotero://select/library/items/{p.zotero_key}", language=None)
            if p.url:
                st.link_button("Read paper ↗", p.url)
            if p.oa_url:
                st.link_button("Open access via Unpaywall ↗", p.oa_url)
    st.download_button(
        f"Download {len(chosen)} selected papers as notes",
        export(r, chosen),
        "reading-list.txt",
        disabled=not chosen,
    )
    st.download_button(
        "Export selected references for Zotero (.ris)",
        ris(chosen).encode("utf-8"),
        "scidb-fetch.ris",
        mime="application/x-research-info-systems",
        disabled=not chosen,
    )
    st.caption(
        "In Zotero choose File → Import and select the RIS file. This exports citations only. Check for duplicates before importing. To look for accessible PDFs, select imported items in Zotero, right-click and choose Find Full Text."
    )
with ask:
    st.caption(
        "Search the retrieved passages. For optional AI summaries, enter an installed Ollama model running on this computer."
    )
    with st.form("question"):
        question = st.text_input(
            "Question", "What limitations and errors were reported?"
        )
        model = st.text_input(
            "Local Ollama model (optional)",
            placeholder="e.g. qwen3.5:4b · leave blank for passages only",
        )
        hybrid = st.toggle(
            "Hybrid search · BM25 + local semantic embeddings",
            value=True,
            help="The first use downloads a small Model2Vec model from Hugging Face. Passage text stays on your computer.",
        )
        submit = st.form_submit_button("Find evidence")
    if submit:
        query = question
        if model.strip():
            try:
                terms = plan(r, question, model.strip())
                if terms:
                    st.caption("Additional search terms · " + terms)
                    query += " " + terms
            except (requests.RequestException, ValueError, KeyError, TypeError):
                st.warning(
                    "Ollama could not expand your query. Searching the original question."
                )
        rows = retrieve(r, query)
        if hybrid:
            try:
                with st.spinner("Ranking passages locally"):
                    rows = retrieve(r, query, load_model().encode)
                st.caption(
                    "Ranked by BM25 and semantic similarity, with repeated passages downweighted."
                )
            except Exception:
                st.warning("Embedding model unavailable. Showing keyword matches only.")
        if model.strip() and rows:
            try:
                with st.spinner("Drafting an answer locally"):
                    claims = synthesize(question, rows, model.strip())
                st.caption("AI draft · Verify each claim against its source.")
                for claim, i in claims:
                    st.text(f"{claim} [{i}]")
                if not claims:
                    st.info("The model returned no usable cited claims.")
            except (requests.RequestException, ValueError, KeyError, TypeError):
                st.warning(
                    "Could not generate a cited answer. Check Ollama and the model name. Evidence is still available below."
                )
        if not rows:
            st.info("No matching passages. Try a more specific term.")
        for i, (_, p, group, text) in enumerate(rows, 1):
            st.text(f"[{i}] {text}")
            if p.url:
                st.link_button(f"[{i}] {group} · {p.title}", p.url)
            else:
                st.text(f"[{i}] {group} · {p.title}")
