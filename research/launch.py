"""Launch the optional dashboard on loopback only."""

import sys
from pathlib import Path


def main():
    try:
        from importlib.util import find_spec

        from streamlit.web import cli

        if not all(find_spec(name) for name in ("model2vec", "pypdf")):
            raise ImportError
    except ImportError as exc:
        raise SystemExit(
            "Install the research dependencies with pip install 'scidb-fetch[research]'"
        ) from exc
    sys.argv = [
        "streamlit",
        "run",
        str(Path(__file__).with_name("app.py")),
        "--server.address=127.0.0.1",
        "--server.port=8511",
        "--browser.gatherUsageStats=false",
    ]
    return cli.main()
