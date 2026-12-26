"""Local HTTP boundary for the research dashboard."""

from collections import OrderedDict
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

from requests import RequestException
from flask import Flask, request, abort, Response
from werkzeug.exceptions import HTTPException

from . import chatgpt, claude, documents, engine, hybrid, ragflow, zotero

app = Flask(__name__)
app.register_blueprint(chatgpt.routes)
app.config.update(
    MAX_CONTENT_LENGTH=21_000_000, TRUSTED_HOSTS=["localhost", "127.0.0.1"]
)
reviews = OrderedDict()
lock = Lock()


@app.before_request
def local_only():
    if request.path.startswith("/api/"):
        origin = request.headers.get("Origin")
        if request.headers.get("X-Research") != "1" or (
            origin and origin != "http://" + request.host
        ):
            abort(403)


@app.after_request
def headers(response):
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
        }
    )
    return response


@app.errorhandler(ValueError)
def invalid(error):
    return {"error": str(error)}, 400


@app.errorhandler(HTTPException)
def http_error(error):
    return {"error": error.description}, error.code


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/api/options")
def options():
    try:
        qwen = engine.default_qwen(engine.local_models())
    except (RequestException, ValueError, TypeError, KeyError, AttributeError):
        qwen = ""
    return {"ragflow": ragflow.configured(), "qwen": qwen}


@app.get("/api/ollama/models")
def ollama_models():
    try:
        return {"models": engine.local_models()}
    except (RequestException, ValueError, TypeError, KeyError, AttributeError):
        return {
            "error": "Open Ollama on this computer, then refresh the model list."
        }, 503


def pdf():
    try:
        return documents.read_pages(request.files["pdf"].read())
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not read this PDF. Try a text-based copy.") from exc


@app.post("/api/identify")
def identify():
    return documents.suggest(pdf())


def current(fields=None):
    with lock:
        entry = reviews.get((request.form if fields is None else fields).get("id"))
        if not entry or monotonic() - entry[0] > 3600:
            raise ValueError("Search expired. Please repeat your search.")
        return entry[1:]


def safe(url):
    return url if url and urlsplit(url).scheme in ("http", "https", "zotero") else ""


def display(key, r):
    return dict(
        id=key,
        title=r.title,
        description=r.description,
        doi=r.doi,
        trace=r.trace,
        warnings=r.warnings,
        papers=[
            dict(
                title=p.title,
                ris=zotero.ris([p]),
                authors=p.authors[:6],
                year=p.year,
                status=p.status,
                url=safe(p.url),
                open=safe(p.oa_url),
                library=safe(p.library_url),
                doi=p.doi,
                source=p.source,
                reasons=sorted(p.reasons),
                use=p.use,
                study_context=bool(engine.study_excerpts(p)),
                searchable=bool(
                    p.use or (p.original and (p.passages or any(p.evidence.values())))
                ),
                original=p.original,
                evidence=p.evidence if p.use or p.original else {},
                abstract=p.abstract,
            )
            for p in r.papers
        ],
    )


@app.post("/api/search")
def search():
    f = request.form
    query = f.get("query", "")
    alias = f.get("alias", "").strip()
    library = f.get("library", "")
    seed = f.get("seed", "").strip()
    if f.get("sample"):
        review = engine.sample()
    elif f.get("private"):
        if not library:
            raise ValueError("Select a Zotero source first.")
        doi, title = engine.dataset(query)
        review = engine.Review(doi, title, [])
    else:
        review = engine.search(
            query,
            alias=alias,
            expanded=bool(f.get("expanded")),
            email=f.get("email", ""),
            seed_doi=seed,
        )
    if library and not f.get("sample"):
        raw = request.files["csl"].read() if library == "file" else None
        try:
            review = zotero.enrich(
                review,
                alias,
                raw=raw,
                pdfs=library == "desktop" and bool(f.get("pdfs")),
            )
        except zotero.LibraryError as exc:
            if f.get("private"):
                raise
            review.warnings.append(str(exc))
    if seed:
        review.papers = [p for p in review.papers if p.doi != seed.lower()]
    key = token_urlsafe()
    with lock:
        reviews[key] = (monotonic(), review, alias)
        while len(reviews) > 12:
            reviews.popitem(last=False)
    return display(key, review)


@app.post("/api/attach")
def attach():
    r, alias = current()
    index = int(request.form["paper"])
    if not 0 <= index < len(r.papers):
        abort(400)
    p = r.papers[index]
    try:
        sections = documents.pdf_sections(request.files["pdf"].read(), p)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unable to read this PDF.") from exc
    documents.add_sections(p, r, sections, alias)
    return display(request.form["id"], r)


@app.post("/api/export")
def export():
    r, _ = current()
    selected = set(request.form["papers"].split(","))
    papers = [p for i, p in enumerate(r.papers) if str(i) in selected]
    return Response(
        zotero.ris(papers) if request.form.get("ris") else engine.export(r, papers),
        mimetype="text/plain",
    )


@app.post("/api/ask")
def ask():
    if request.is_json:
        if not request.content_length or request.content_length > 8192:
            abort(400)
        f = request.get_json(cache=False, silent=True)
        if not isinstance(f, dict) or not all(
            isinstance(v, (str, bool)) for v in f.values()
        ):
            abort(400)
        key = f.pop("api_key", None)
        if not isinstance(key, str):
            abort(400)
    else:
        f = request.form
        key = None
    r, alias = current(f)
    if not isinstance(f.get("question"), str):
        raise ValueError("Enter a question.")
    q = f["question"].strip()
    if not 1 <= len(q) <= 500:
        raise ValueError("Enter a question up to 500 characters.")
    session = bool(request.headers.get("X-Ask-Session"))
    provider = f.get("provider") or (
        "plan"
        if session
        else "key"
        if key is not None
        else "ollama"
        if f.get("model")
        else "excerpts"
    )
    if provider not in ("plan", "key", "claude", "qwen", "ollama", "excerpts"):
        abort(400)
    if session != (provider == "plan") or (key is not None) != (
        provider in ("key", "claude")
    ):
        raise ValueError(
            "The selected provider and credentials do not match. Reconnect or choose another mode."
        )
    cloud = provider in ("plan", "key", "claude")
    if cloud and f.get("consent") != "yes":
        raise ValueError(
            "Confirm sending this question and excerpts to the selected provider."
        )
    source = {
        "plan": "ChatGPT plan",
        "key": "OpenAI API",
        "claude": "Claude Sonnet 4.6",
        "qwen": "Qwen",
        "ollama": "Ollama",
        "excerpts": "Source excerpts",
    }[provider]
    if provider == "claude":
        claude.validate(key)
    elif provider == "key":
        entry = chatgpt.one_request(key)
        key = None
    model = ""
    query = q
    warnings = []
    if provider in ("ollama", "qwen"):
        try:
            installed = engine.local_models()
            model = (
                engine.default_qwen(installed)
                if provider == "qwen"
                else f.get("model", "")
            )
            if not model or model not in installed:
                raise ValueError("Local model unavailable")
            if provider == "ollama":
                query += " " + engine.plan(r, q, model)
        except Exception:
            warnings.append(f"{source} is unavailable. Showing source excerpts.")
            model = ""
    try:
        rows = engine.retrieve(
            r, query, hybrid.load_model().encode if f.get("hybrid") else None
        )
    except Exception:
        warnings.append("Semantic retrieval unavailable. Using keyword search.")
        rows = engine.retrieve(r, query)
    claims = []
    if engine.LIMIT_QUESTION.search(q):
        if any(group == engine.UNVERIFIED for _, _, group, _ in rows):
            warnings.append(
                "Some excerpts come from studies whose dataset use is unverified. Their limitations may apply only to the study."
            )
        if not rows:
            warnings.append(
                "No relevant study text was available. Attach a matching paper PDF under Evidence and sources. No excerpts were sent to an AI provider."
            )
    if rows and (cloud or model):
        try:
            if provider == "claude":
                model = claude.MODEL

                def generate(*args):
                    return claude.complete(key, *args)
            elif cloud:
                if session:
                    entry = chatgpt.current()
                model = f.get("remote_model", "") if session else "gpt-4.1-mini"

                def generate(*args):
                    return chatgpt.complete(entry, *args)
            else:
                generate = None
            claims = engine.synthesize(q, rows, model, generate=generate)
            if not claims:
                warnings.append(
                    f"{source} returned no supported claims. Showing source passages."
                )
        except chatgpt.ProviderError as exc:
            warnings.append(str(exc))
        except Exception:
            warnings.append(
                f"{source} could not provide a cited answer. Showing source passages."
            )
    if provider == "key":
        entry.access = ""
    key = None
    extra = []
    if f.get("ragflow") and not cloud:
        try:
            extra = ragflow.passages(r, alias, q)
        except Exception:
            warnings.append(
                "RAGFlow lookup failed. Check your server and index settings."
            )
    return dict(
        warnings=warnings,
        claims=claims,
        source=source,
        extra=extra,
        rows=[
            dict(
                title=p.title,
                url=safe(p.url),
                group=group,
                text=text,
                use=p.use,
                unverified=group == engine.UNVERIFIED,
            )
            for _, p, group, text in rows
        ],
    )
