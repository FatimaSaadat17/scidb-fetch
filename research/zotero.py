"""Export citations and add references through Zotero OAuth 1.0a."""

import os
from secrets import token_hex, token_urlsafe
from threading import Lock, Timer
from time import monotonic
from urllib.parse import parse_qs, urlencode

import requests
from flask import Blueprint, request, make_response
from requests_oauthlib import OAuth1

routes = Blueprint("zotero", __name__)
HOST = "127.0.0.1:8511"
CALLBACK = f"http://{HOST}/zotero/callback"
OAUTH = "https://www.zotero.org/oauth/"
sessions = {}
lock = Lock()


def clean(text):
    return " ".join(text.split()) if isinstance(text, str) else ""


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


def item(record):
    """Convert the dashboard's saved RIS metadata, excluding notes and passages."""
    if not isinstance(record, str) or len(record) > 50000:
        raise ValueError("Invalid citation.")
    fields = {}
    authors = []
    for line in record.splitlines():
        tag, _, value = line.partition("  - ")
        if tag == "AU" and value:
            authors.append({"creatorType": "author", "name": value})
        elif value:
            fields[tag] = value
    if not fields.get("TI"):
        raise ValueError("Missing citation title.")
    kind = {
        "CONF": "conferencePaper",
        "THES": "thesis",
        "RPRT": "report",
        "CHAP": "bookSection",
    }.get(fields.get("TY"), "journalArticle")
    data = {"itemType": kind, "title": fields["TI"], "creators": authors}
    mapping = {"PY": "date", "UR": "url"}
    if kind == "journalArticle":
        mapping.update(JO="publicationTitle", IS="issue", VL="volume", DO="DOI")
    elif "DO" in fields:
        data["extra"] = "DOI: " + fields["DO"]
    if "SP" in fields and kind in ("journalArticle", "bookSection", "conferencePaper"):
        data["pages"] = "-".join(
            dict.fromkeys(fields[k] for k in ("SP", "EP") if k in fields)
        )
    data.update({name: fields[k] for k, name in mapping.items() if k in fields})
    return data


def expire(sid):
    with lock:
        sessions.pop(sid, None)


def remember(sid, data, seconds):
    with lock:
        sessions[sid] = {**data, "expires": monotonic() + seconds}
    schedule_expiry(sid, seconds)


def schedule_expiry(sid, seconds):
    def check():
        with lock:
            if sid not in sessions:
                return
            remaining = sessions[sid]["expires"] - monotonic()
            if remaining <= 0:
                sessions.pop(sid)
                return
        schedule_expiry(sid, remaining)

    timer = Timer(seconds, check)
    timer.daemon = True
    timer.start()


def current():
    sid = request.headers.get("X-Zotero-Session", "")
    with lock:
        data = sessions.get(sid)
        if not data or data["expires"] <= monotonic():
            return None
        return data


def exchange(stage, **kwargs):
    auth = OAuth1(
        os.environ["ZOTERO_CLIENT_KEY"], os.environ["ZOTERO_CLIENT_SECRET"], **kwargs
    )
    try:
        reply = requests.post(
            OAUTH + stage, auth=auth, timeout=15, allow_redirects=False
        )
        if reply.status_code == 200:
            form = parse_qs(reply.text)
            return {k: v[0] for k, v in form.items()}
    except requests.RequestException:
        pass
    return {}


@routes.post("/api/zotero/start")
def start():
    if request.host != HOST:
        raise ValueError("Open http://127.0.0.1:8511 to sign in.")
    if not all(os.getenv(k) for k in ("ZOTERO_CLIENT_KEY", "ZOTERO_CLIENT_SECRET")):
        raise ValueError(
            "Zotero sign-in needs app setup. See the research guide or export RIS from Saved."
        )
    temp = exchange("request", callback_uri=CALLBACK)
    token = temp.get("oauth_token")
    if not token or not temp.get("oauth_token_secret"):
        raise ValueError("Zotero could not start sign-in. Check app registration.")
    sid, nonce = token_urlsafe(), token_urlsafe()
    remember(
        sid, {"token": token, "secret": temp["oauth_token_secret"], "nonce": nonce}, 300
    )
    params = urlencode(
        dict(
            oauth_token=token,
            library_access=1,
            write_access=1,
            notes_access=0,
            all_groups="none",
        )
    )
    reply = make_response({"session": sid, "url": OAUTH + "authorize?" + params})
    reply.set_cookie(
        "zotero_flow",
        nonce,
        httponly=True,
        samesite="Lax",
        max_age=300,
        path="/zotero/callback",
    )
    return reply


@routes.get("/zotero/callback")
def callback():
    nonce = request.cookies.get("zotero_flow")
    token = request.args.get("oauth_token")
    verifier = request.args.get("oauth_verifier")
    if request.host != HOST or not nonce or not token or not verifier:
        return "Sign-in cancelled or invalid. Return to the dashboard.", 400
    with lock:
        sid = next(
            (
                s
                for s, d in sessions.items()
                if d.get("nonce") == nonce
                and d.get("token") == token
                and d["expires"] > monotonic()
            ),
            None,
        )
        if not sid:
            return "Invalid or expired sign-in.", 400
        data = sessions[sid]
        data.pop("nonce")
    result = exchange(
        "access",
        resource_owner_key=token,
        resource_owner_secret=data["secret"],
        verifier=verifier,
    )
    user, key = result.get("userID", ""), result.get("oauth_token_secret")
    if not user.isdecimal() or not key:
        expire(sid)
        return "Zotero authorization failed. Return to the dashboard.", 400
    with lock:
        if sessions.get(sid) is not data:
            return "Session closed.", 400
        # Never expose the API key to browser JavaScript.
        data.clear()
        data.update(
            user=user, key=key, expires=monotonic() + 1800, added=set(), writing=Lock()
        )
    reply = make_response("Zotero connected. Close this tab and return to scidb-fetch.")
    reply.delete_cookie("zotero_flow", path="/zotero/callback")
    return reply


@routes.post("/api/zotero/status")
def status():
    data = current()
    if not data:
        return {"error": "Zotero connection ended. Sign in again."}, 401
    return {"connected": "key" in data}


@routes.post("/api/zotero/disconnect")
def disconnect():
    expire(request.headers.get("X-Zotero-Session", ""))
    return {"connected": False}


@routes.post("/api/zotero/add")
def add():
    data = current()
    if not data or "key" not in data:
        return {"error": "Reconnect Zotero to add references."}, 401
    payload = request.get_json()
    records = payload.get("records") if isinstance(payload, dict) else None
    if not isinstance(records, list) or not 1 <= len(records) <= 50:
        raise ValueError("Select 1 to 50 references.")
    items = [item(record) for record in records]
    identities = [
        (i.get("DOI") or i.get("url") or i["title"]).casefold() for i in items
    ]
    with data["writing"]:
        if current() is not data:
            return {"error": "Zotero session ended."}, 401
        pending = {}
        for identity, citation in zip(identities, items):
            if identity not in data["added"]:
                pending.setdefault(identity, citation)
        if pending:
            try:
                response = requests.post(
                    f"https://api.zotero.org/users/{data['user']}/items",
                    headers={
                        "Zotero-API-Key": data["key"],
                        "Zotero-API-Version": "3",
                        "Zotero-Write-Token": token_hex(16),
                    },
                    json=list(pending.values()),
                    timeout=20,
                    allow_redirects=False,
                )
                if response.status_code in (401, 403):
                    return {
                        "error": "Check Zotero library write permission and reconnect."
                    }, 403
                if response.status_code != 200:
                    raise requests.RequestException()
                success = response.json().get("successful")
                if not isinstance(success, dict):
                    raise ValueError()
            except (requests.RequestException, ValueError, AttributeError):
                return {
                    "error": "Import unconfirmed. Check Zotero before retrying."
                }, 502
            data["added"].update(k for i, k in enumerate(pending) if str(i) in success)
        return {"added": [i for i, k in enumerate(identities) if k in data["added"]]}
