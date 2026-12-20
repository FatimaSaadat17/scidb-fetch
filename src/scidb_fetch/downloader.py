"""Stream to a partial file, publishing only complete downloads."""

import re
import shutil
from pathlib import Path

import requests
from tqdm import tqdm

from .client import FetchError, File, check_response, headers


def download(file: File, root: Path, token: str | None = None) -> Path:
    """Resume a .part file where possible and restart if Range is ignored."""
    target = root / file.name
    partial = target.with_name(target.name + ".part")
    if (
        not target.resolve().is_relative_to(root.resolve())
        or target.is_symlink()
        or partial.is_symlink()
    ):
        raise FetchError(f"Unsafe output path: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    total = file.size
    if target.exists():
        if target.is_file() and total == target.stat().st_size:
            return target
        raise FetchError(f"Output already exists: {target}")
    offset = partial.stat().st_size if partial.exists() else 0
    if offset and offset == total:
        return partial.rename(target)
    if total is not None and offset > total:
        offset = 0
    request_headers = {"Accept-Encoding": "identity", **headers(file.url, token)}
    if offset:
        request_headers["Range"] = f"bytes={offset}-"
    with requests.get(
        file.url, headers=request_headers, stream=True, timeout=(15, 90)
    ) as response:
        check_response(response)
        if "json" in response.headers.get(
            "Content-Type", ""
        ).lower() and target.suffix.lower() not in {".json", ".jsonl", ".geojson"}:
            raise FetchError("Download returned JSON. Check file access and URL.")
        length = response.headers.get("Content-Length")
        if response.status_code == 206:
            match = re.fullmatch(
                r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", "")
            )
            if not match:
                raise FetchError("Missing or invalid Content-Range")
            start, end, size = map(int, match.groups())
            if (
                start != offset
                or end != size - 1
                or start > end
                or total not in (None, size)
            ):
                raise FetchError("Unexpected download range or size")
            total = size
        elif response.status_code == 200:
            offset = 0
        else:
            raise FetchError(f"Unexpected download status {response.status_code}")
        if length is not None:
            expected = offset + int(length)
            if total not in (None, expected):
                raise FetchError("Download length differs from metadata")
            total = expected
        free = shutil.disk_usage(target.parent).free
        reclaim = partial.stat().st_size if not offset and partial.exists() else 0
        if total is not None and total - offset > free + reclaim:
            raise FetchError(f"Insufficient disk space for {target.name}")
        with (
            partial.open("ab" if offset else "wb") as out,
            tqdm(
                total=total, initial=offset, desc=target.name, unit="B", unit_scale=True
            ) as progress,
        ):
            for chunk in response.iter_content(1024 * 1024):
                out.write(chunk)
                progress.update(len(chunk))
    if total is not None and partial.stat().st_size != total:
        raise FetchError(f"Incomplete download: {target.name}")
    return partial.rename(target)
