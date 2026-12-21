"""Download selected Science Data Bank and Zenodo files."""

from collections.abc import Iterable
from pathlib import Path
from urllib.parse import urlsplit

from .client import File, FetchError, download_url as _url, list_files, safe_name
from .downloader import download
from .extractor import extract_archive

_DRIVE_MOUNT = Path("/content/drive")

__all__ = ["fetch", "fetch_to_drive", "list_files", "File", "FetchError"]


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


def fetch_to_drive(
    dataset_id: str,
    files: Iterable[str] | None = None,
    folder: str = "scidb-fetch",
    extract: bool = True,
    cleanup: bool = False,
    token: str | None = None,
) -> list[Path]:
    """Mount Google Drive in Colab and stream files into a folder under My Drive."""
    if Path(folder).is_absolute() or ".." in Path(folder).parts:
        raise ValueError("Use a relative folder inside My Drive")
    try:
        from google.colab import drive
    except ImportError as exc:
        raise FetchError(
            "fetch_to_drive requires Google Colab. Use fetch with out_dir locally."
        ) from exc
    mount = _DRIVE_MOUNT
    drive.mount(str(mount))
    root = mount / "MyDrive"
    if not root.is_dir():
        raise FetchError(
            "Google Drive is not mounted. Check the Colab authorization prompt."
        )
    target = root / folder
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Folder must stay inside My Drive")
    return fetch(dataset_id, files, target, extract, cleanup, token)
