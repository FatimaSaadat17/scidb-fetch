"""Run the bundled React application on loopback."""


def main():
    try:
        from .app import app
        from .chatgpt import shutdown
    except ImportError as exc:
        raise SystemExit(
            "Install the preview from the checkout with pip install -e '.[research]'"
        ) from exc
    from werkzeug.serving import WSGIRequestHandler

    class PrivateHandler(WSGIRequestHandler):
        # Callback URLs can carry a one-time authorization code and state.
        def log_request(self, code="-", size="-"):
            self.log("info", "%s %s", self.command, code)

    try:
        app.run(
            host="127.0.0.1", port=8511, debug=False, request_handler=PrivateHandler
        )
    finally:
        shutdown()


if __name__ == "__main__":
    main()
