"""Short-lived OpenAI connections for a single local dashboard tab."""

import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

import jwt
import requests
from flask import Blueprint, make_response, redirect, request

AUTH = "https://auth.openai.com"
API = "https://api.openai.com/v1"
CALLBACK = "http://127.0.0.1:8511/auth/callback"
SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
routes = Blueprint("chatgpt", __name__)
SESSION = 1800
PENDING = 300
lock = threading.Lock()


class ProviderError(ValueError):
    """Only fixed messages safe for display, never upstream exception details."""


@dataclass(repr=False)
class Connection:
    deadline: float
    state: str = ""
    browser: str = ""
    verifier: str = ""
    nonce: str = ""
    client: str = ""
    access: str = ""
    refresh: str = ""
    models: tuple = ()
    error: str = ""


connections: dict[str, Connection] = {}


def host_id():
    """The only persistent value is an installation UUID unrelated to identity."""
    path = Path.home() / ".config" / "scidb-fetch" / "host-id"
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with os.fdopen(
            os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
        ) as f:
            f.write(uuid.uuid4().urn)
    except FileExistsError:
        pass
    return uuid.UUID(path.read_text().strip()).urn


def send(method, url, **kwargs):
    """Fixed HTTPS destinations only. No .netrc credentials or redirects."""
    timeout = (3, 6) if url.endswith("/revoke") else (5, 60)
    with requests.Session() as client:
        client.trust_env = False
        return client.request(
            method, url, allow_redirects=False, timeout=timeout, **kwargs
        )


def checked(response):
    if response.status_code in (401, 403):
        raise ProviderError(
            "OpenAI denied access. Disconnect and check your plan or key."
        )
    if response.status_code == 429:
        raise ProviderError("OpenAI usage limit reached. Check usage or try later.")
    if response.status_code != 200:
        raise ProviderError(
            "OpenAI could not complete this request. Check model access and try again."
        )
    return response


def revoke(client, refresh):
    if not refresh:
        return True
    for delay in (0, 0.5):
        time.sleep(delay)
        try:
            response = send(
                "POST",
                AUTH + "/api/accounts/oauth/revoke",
                data={
                    "client_id": client,
                    "token": refresh,
                    "token_type_hint": "refresh_token",
                },
            )
            if response.status_code == 200:
                return True
            if response.status_code < 500:
                break
        except requests.RequestException:
            continue
    return False


def forget(key):
    with lock:
        entry = connections.pop(key, None)
    if not entry:
        return True
    entry.access = entry.verifier = entry.nonce = ""
    refresh, entry.refresh = entry.refresh, ""
    return revoke(entry.client, refresh)


def shutdown():
    """Best effort cleanup on a normal server stop."""
    with lock:
        keys = list(connections)
    for key in keys:
        forget(key)


def expire(key):
    with lock:
        entry = connections.get(key)
        if not entry:
            return
        remaining = entry.deadline - time.monotonic()
        if remaining > 0:
            timer = threading.Timer(remaining, expire, args=(key,))
            timer.daemon = True
            timer.start()
            return
    forget(key)


def register(entry):
    key = secrets.token_urlsafe(32)
    with lock:
        if len(connections) >= 32:
            raise ProviderError(
                "Too many active connections. Wait for a session to expire."
            )
        connections[key] = entry
    expire(key)
    return key


def current():
    with lock:
        entry = connections.get(request.headers.get("X-Ask-Session", ""))
        if not entry or time.monotonic() >= entry.deadline:
            raise ProviderError("Connection expired. Reconnect to use OpenAI.")
        return entry


def verify_identity(token, client, nonce):
    kid = jwt.get_unverified_header(token)["kid"]
    keys = checked(send("GET", AUTH + "/.well-known/jwks.json")).json()["keys"]
    signing = next(
        k
        for k in keys
        if k["kid"] == kid and k["kty"] == "RSA" and k.get("use", "sig") == "sig"
    )
    key = jwt.PyJWK.from_dict(signing, algorithm="RS256").key
    identity = jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        issuer=AUTH,
        audience=client,
        options={"require": ["exp", "iat", "sub", "nonce", "aud", "iss"]},
    )
    if not identity["sub"] or not secrets.compare_digest(identity["nonce"], nonce):
        raise ProviderError("Could not verify the sign-in.")


@routes.post("/api/ai/start")
def start():
    if request.host != "127.0.0.1:8511":
        raise ProviderError("Open http://127.0.0.1:8511 to sign in.")
    try:
        host = host_id()
    except (OSError, ValueError):
        raise ProviderError("Cannot initialize the local installation ID.") from None
    entry = Connection(
        time.monotonic() + PENDING,
        state=secrets.token_urlsafe(32),
        browser=secrets.token_urlsafe(32),
        nonce=secrets.token_urlsafe(32),
        verifier=secrets.token_urlsafe(64),
    )
    digest = hashlib.sha256(entry.verifier.encode()).digest()
    params = dict(
        client_id="dynamic_agent_client",
        agent_name_hint="scidb-fetch",
        ext_agent_host_id=host,
        response_type="code",
        redirect_uri=CALLBACK,
        scope=SCOPES,
        resource=API,
        state=entry.state,
        nonce=entry.nonce,
        code_challenge_method="S256",
        code_challenge=base64.urlsafe_b64encode(digest).decode().rstrip("="),
    )
    response = make_response(
        {
            "session": register(entry),
            "url": AUTH + "/api/accounts/authorize?" + urlencode(params),
        }
    )
    response.set_cookie(
        "scidb_login",
        entry.browser,
        httponly=True,
        samesite="Lax",
        path="/auth/callback",
        max_age=PENDING,
    )
    return response


@routes.get("/auth/callback")
def callback():
    state = request.args.get("state", "")
    browser = request.cookies.get("scidb_login", "")
    with lock:
        match = next(
            (
                (key, c)
                for key, c in connections.items()
                if state
                and c.state == state
                and browser
                and c.browser == browser
                and c.deadline > time.monotonic()
            ),
            None,
        )
        if not match:
            return "Sign-in expired or invalid. Close this tab and start again.", 400
        key, entry = match
        entry.state = entry.browser = ""
    refresh = ""
    client = request.args.get("client_id", "")
    try:
        if (
            request.args.get("error")
            or not request.args.get("code")
            or not re.fullmatch(r"[A-Za-z0-9_-]{5,200}", client)
            or client == "dynamic_agent_client"
        ):
            raise ProviderError("Sign-in was canceled or incomplete.")
        tokens = checked(
            send(
                "POST",
                AUTH + "/api/accounts/oauth/token",
                data=dict(
                    grant_type="authorization_code",
                    client_id=client,
                    code=request.args["code"],
                    code_verifier=entry.verifier,
                    redirect_uri=CALLBACK,
                    resource=API,
                ),
            )
        ).json()
        refresh = tokens.get("refresh_token", "")
        verify_identity(tokens["id_token"], client, entry.nonce)
        if (
            "chatgpt.tokens.use.direct" not in tokens["scope"].split()
            or tokens["token_type"].lower() != "bearer"
        ):
            raise ProviderError(
                "ChatGPT plan access was not granted. Check plan eligibility or use an API key."
            )
        access = tokens["access_token"]
        catalog = checked(
            send("GET", API + "/models", headers={"Authorization": "Bearer " + access})
        ).json()
        models = tuple(
            {"id": m["slug"], "label": m["display_name"]}
            for m in catalog["models"]
            if m.get("visibility") == "list"
        )
        if not models:
            raise ProviderError("No eligible models on this ChatGPT plan.")
        duration = min(SESSION, int(tokens["expires_in"]) - 30)
        with lock:
            if (
                connections.get(key) is not entry
                or entry.deadline <= time.monotonic()
                or duration <= 0
            ):
                raise ProviderError("Sign-in expired. Try again.")
            entry.deadline = time.monotonic() + duration
            entry.client, entry.access, entry.refresh, entry.models = (
                client,
                access,
                refresh,
                models,
            )
    except Exception as exc:
        entry.error = (
            str(exc)
            if isinstance(exc, ProviderError)
            else "Could not verify the ChatGPT connection. Try again."
        )
        if not revoke(client, refresh):
            entry.error += " Check access in ChatGPT settings."
    finally:
        entry.verifier = entry.nonce = ""
    response = redirect("/auth/finished")
    response.delete_cookie("scidb_login", path="/auth/callback")
    return response


@routes.get("/auth/finished")
def finished():
    return (
        "Return to the scidb-fetch tab to check the connection. You may close this tab."
    )


def one_request(key):
    """This object is request-local and never enters the session registry."""
    if not isinstance(key, str) or not re.fullmatch(
        r"sk-(?!ant-)[A-Za-z0-9_-]{15,700}", key
    ):
        raise ProviderError("Enter a valid OpenAI API key.")
    return Connection(
        time.monotonic() + 120, access=key, models=({"id": "gpt-4.1-mini"},)
    )


@routes.post("/api/ai/status")
def status():
    entry = current()
    return {"models": entry.models, "error": entry.error}


@routes.post("/api/ai/disconnect")
def disconnect():
    return {"revoked": forget(request.headers.get("X-Ask-Session", ""))}


def complete(entry, model, instruction, payload):
    if (
        not any(m["id"] == model for m in entry.models)
        or entry.deadline <= time.monotonic()
    ):
        raise ProviderError("Reconnect and choose an available model.")
    body = {
        "model": model,
        "store": False,
        "stream": True,
        "input": [
            {
                "role": "user",
                "content": instruction + "\n" + json.dumps(payload, ensure_ascii=False),
            }
        ],
    }
    with send(
        "POST",
        API + "/responses",
        headers={"Authorization": "Bearer " + entry.access},
        json=body,
        stream=True,
    ) as response:
        checked(response)
        for line in response.iter_lines():
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                break
            event = json.loads(data)
            if event["type"] == "response.completed":
                text = "".join(
                    part["text"]
                    for item in event["response"]["output"]
                    if item.get("type") == "message"
                    for part in item["content"]
                    if part["type"] == "output_text"
                )
                return json.loads(text)
            if event["type"] in ("error", "response.failed", "response.incomplete"):
                if b"subscription_sharing_usage_" in data:
                    raise ProviderError(
                        "ChatGPT plan usage unavailable. Check your usage settings."
                    )
                break
    raise ProviderError("OpenAI returned an incomplete answer. Try again.")
