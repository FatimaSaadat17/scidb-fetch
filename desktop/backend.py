"""Run the existing dashboard on loopback for one Electron process."""

import secrets
import sys
import threading
from time import monotonic

from flask import abort, make_response, redirect, request
from werkzeug.serving import WSGIRequestHandler, make_server

from research.app import app
from research.chatgpt import shutdown


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        # Never log OAuth callback URLs.
        pass


def configure(token):
    handoffs = {}
    lock = threading.Lock()
    callbacks = {"/auth/callback", "/auth/finished", "/zotero/callback"}

    @app.before_request
    def desktop_only():
        if request.path in callbacks or request.endpoint == "browser_login":
            return
        if not secrets.compare_digest(request.headers.get("X-Desktop", ""), token):
            abort(403)

    @app.after_request
    def transfer_login(response):
        # Set the anti-forgery cookie in the system browser that receives the callback.
        if (
            request.path in ("/api/ai/start", "/api/zotero/start")
            and response.status_code == 200
        ):
            payload = response.get_json()
            ticket = secrets.token_urlsafe(32)
            now = monotonic()
            with lock:
                handoffs.pop(request.path, None)
                handoffs[request.path] = (
                    ticket,
                    now + 60,
                    payload["url"],
                    response.headers.pop("Set-Cookie"),
                )
            payload["url"] = f"http://127.0.0.1:8511/desktop/login/{ticket}"
            response.set_data(app.json.dumps(payload))
        return response

    @app.get("/desktop/login/<ticket>")
    def browser_login(ticket):
        with lock:
            path = next((k for k, v in handoffs.items() if v[0] == ticket), None)
            if not path or request.host != "127.0.0.1:8511":
                abort(404)
            _, deadline, url, cookie = handoffs.pop(path)
        if monotonic() >= deadline:
            abort(410)
        response = make_response(redirect(url))
        response.headers.add("Set-Cookie", cookie)
        return response


def main():
    token = secrets.token_urlsafe(32)
    configure(token)
    port = 0 if "--smoke-test" in sys.argv else 8511
    with make_server(
        "127.0.0.1", port, app, threaded=True, request_handler=QuietHandler
    ) as server:

        def watch_parent():
            sys.stdin.buffer.read(1)
            server.shutdown()

        threading.Thread(target=watch_parent, daemon=True).start()
        print(f"READY {server.server_port} {token}", flush=True)
        try:
            server.serve_forever(poll_interval=0.2)
        finally:
            shutdown()


if __name__ == "__main__":
    main()
