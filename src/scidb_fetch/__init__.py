"""Download selected Science Data Bank files."""

from collections.abc import Iterable
from pathlib import Path
from urllib.parse import urlsplit

from .client import File, FetchError, download_url as _url, list_files, safe_name
from .downloader import download
from .extractor import extract_archive

__all__ = ["fetch", "list_files", "File", "FetchError"]


def fetch(
    dataset_id: str | None = None,
    files: Iterable[str] | None = None,
    out_dir: str | Path = "./data",
    extract: bool = True,
    cleanup: bool = False,
    token: str | None = None,
    *,
    file_id: str | None = None,
    download_url: str | None = None,
) -> list[Path]:
    """Fetch exact relative paths. For a direct source, files supplies one output name."""
    names = (
        [files]
        if isinstance(files, str)
        else list(files)
        if files is not None
        else None
    )
    if file_id or download_url:
        if (file_id and download_url) or not names or len(names) != 1:
            raise ValueError("Provide one direct source and one output filename")
        url = _url(file_id) if file_id else download_url
        if not url:
            raise ValueError("Missing download URL")
        if urlsplit(url).scheme not in ("https", "http") or not urlsplit(url).hostname:
            raise ValueError("Expected an HTTP(S) download URL")
        selected = [File(safe_name(names[0]), file_id, None, url)]
    else:
        if not dataset_id:
            raise ValueError("Provide a dataset ID, file ID or download URL")
        available = {item.name: item for item in list_files(dataset_id, token)}
        missing = set(names or []) - available.keys()
        if missing:
            raise FetchError("Unknown files: " + ", ".join(sorted(missing)))
        selected = (
            list(available.values())
            if names is None
            else [available[n] for n in dict.fromkeys(names)]
        )
    results = []
    for item in selected:
        path = download(item, Path(out_dir), token)
        results.append(extract_archive(path, cleanup) if extract else path)
    return results
