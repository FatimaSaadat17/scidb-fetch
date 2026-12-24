"""Run the bundled React application on loopback."""


def main():
    try:
        from .app import app
    except ImportError as exc:
        raise SystemExit(
            "Install the preview from the checkout with pip install -e '.[research]'"
        ) from exc
    app.run(host="127.0.0.1", port=8511, debug=False)


if __name__ == "__main__":
    main()
