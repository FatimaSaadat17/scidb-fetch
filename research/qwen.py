"""Stream a user-requested Qwen installation through the local Ollama server."""

import json
from threading import Lock

import requests
from flask import Blueprint, Response, request

from . import engine

routes = Blueprint("qwen", __name__)
MODEL = "qwen3.5:4b"
pulling = Lock()


def progress():
    if not pulling.acquire(blocking=False):
        yield {"error": "A download is already running. Check again shortly."}
        return
    try:
        if MODEL in engine.local_models():
            yield {"ready": True}
            return
        with requests.Session() as client:
            client.trust_env = False
            with client.post(
                "http://127.0.0.1:11434/api/pull",
                json={"model": MODEL, "stream": True},
                stream=True,
                timeout=(3, 120),
                allow_redirects=False,
            ) as response:
                if response.status_code != 200:
                    yield {
                        "error": "Ollama could not start the download. Check for updates and retry."
                    }
                    return
                for line in response.iter_lines(chunk_size=128):
                    if not line:
                        continue
                    event = json.loads(line)
                    if not isinstance(event, dict) or event.get("error"):
                        break
                    if event.get("status") == "success":
                        if MODEL in engine.local_models():
                            yield {"ready": True}
                            return
                        break
                    total = event.get("total")
                    done = event.get("completed", 0)
                    if isinstance(total, int) and total > 0 and isinstance(done, int):
                        yield {"percent": max(0, min(100, done * 100 // total))}
                    else:
                        yield {
                            "status": "Verifying model…"
                            if "verif" in str(event.get("status"))
                            else "Preparing model…"
                        }
        yield {
            "error": "Download incomplete. Check disk space and the network, then retry."
        }
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        yield {
            "error": "Could not complete the download. Check Ollama and your connection."
        }
    finally:
        pulling.release()


@routes.post("/api/ollama/qwen")
def download():
    if request.get_json(silent=True) != {"confirm": MODEL}:
        raise ValueError("Confirm the Qwen download first.")
    return Response(
        (json.dumps(event) + "\n" for event in progress()),
        mimetype="application/x-ndjson",
    )
