"""Resolve Science Data Bank versions and paginated directory listings."""

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, quote, urlencode, urlsplit

import requests

API = "https://www.scidb.cn/api"
PAGE = 100


class FetchError(RuntimeError):
    """Metadata, transfer or extraction failed."""


@dataclass(frozen=True)
class File:
    """A dataset-relative name, identifier, byte count and source URL."""

    name: str
    file_id: str | None
    size: int | None
    url: str


def download_url(file_id: str) -> str:
    return "https://china.scidb.cn/download?" + urlencode({"fileId": file_id})


def headers(url: str, token: str | None) -> dict[str, str]:
    """Keep credentials on the two HTTPS service origins."""
    parts = urlsplit(url)
    if (
        token
        and parts.scheme == "https"
        and parts.netloc in {"www.scidb.cn", "china.scidb.cn"}
    ):
        return {"Authorization": f"Bearer {token}"}
    return {}


def check_response(response: requests.Response) -> None:
    if response.status_code in (401, 403) or "text/html" in response.headers.get(
        "Content-Type", ""
    ):
        raise FetchError(
            "Access denied or login page returned. Check dataset permissions and token."
        )
    response.raise_for_status()


def _query(route: str, token: str | None, **kwargs: Any) -> Any:
    url = API + route
    method = requests.post if "json" in kwargs else requests.get
    with method(url, headers=headers(url, token), timeout=30, **kwargs) as response:
        check_response(response)
        body = response.json()
    if body["code"] != 20000:
        message = body.get("messageEn") or body.get("message") or body["code"]
        raise FetchError(
            f"ScienceDB error: {message}. Check dataset ID and access permissions."
        )
    return body["data"]


def safe_name(name: str) -> str:
    """Validate a single filename supplied by the service."""
    if (
        not isinstance(name, str)
        or name in ("", ".", "..")
        or any(c in name for c in "/\\\0:")
    ):
        raise FetchError(f"Invalid file name: {name!r}")
    return name


def _resolve_doi(doi: str) -> str:
    """Look up the registered URL without forwarding credentials or following it."""
    try:
        with requests.get(
            "https://doi.org/api/handles/" + quote(doi),
            params={"type": "URL"},
            timeout=30,
        ) as response:
            response.raise_for_status()
            for record in response.json()["values"]:
                if record["type"] != "URL":
                    continue
                url = record["data"]["value"]
                parts = urlsplit(url)
                if parts.hostname in {
                    "www.scidb.cn",
                    "scidb.cn",
                } and "dataSetId" in parse_qs(parts.query):
                    return url
    except (
        requests.RequestException,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
    ) as exc:
        raise FetchError(
            "Could not resolve DOI. Check its spelling or use the ScienceDB dataSetId."
        ) from exc
    raise FetchError(
        "DOI has no ScienceDB detail URL. Use the dataSetId from scidb.cn."
    )


def list_files(dataset_id: str, token: str | None = None) -> list[File]:
    """List files by DOI, dataset ID or versioned ScienceDB detail URL."""
    dataset_id = dataset_id.strip()
    match = re.fullmatch(
        r"(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?(10\.\d{4,9}/\S+)", dataset_id, re.I
    )
    if match:
        dataset_id = _resolve_doi(match[1])
    version = None
    if "://" in dataset_id:
        parts = urlsplit(dataset_id)
        query = parse_qs(parts.query)
        if (
            parts.hostname not in {"www.scidb.cn", "scidb.cn"}
            or "dataSetId" not in query
        ):
            raise ValueError("Expected a scidb.cn detail URL with dataSetId")
        dataset_id = query["dataSetId"][0]
        version = query.get("version", [None])[0]
    if not re.fullmatch(r"[\w-]+", dataset_id):
        raise ValueError("Expected a DOI, dataSetId or scidb.cn detail URL")
    try:
        if not version:
            versions = _query(
                "/sdb-dataset-version-service/versionList",
                token,
                params={"dataSetId": dataset_id},
            )["list"]
            if not versions:
                raise FetchError(
                    "No public versions found. Check dataset ID and permissions."
                )
            version = max(
                (v["version"] for v in versions), key=lambda v: int(v.removeprefix("V"))
            )
        return _walk(dataset_id, version, token)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
        raise FetchError(
            "Unexpected ScienceDB metadata. Check access or supply a direct file ID or URL."
        ) from exc


def _walk(dataset_id: str, version: str, token: str | None) -> list[File]:
    pending = [("/" + version, "")]
    result = []
    seen = set()
    while pending:
        path, prefix = pending.pop()
        offset = 0
        while True:
            rows = _query(
                "/gin-sdb-filetree/public/file/childrenFileListByPath",
                token,
                json={
                    "dataSetId": dataset_id,
                    "version": version,
                    "path": path,
                    "lastIndex": offset,
                    "pageSize": PAGE,
                },
            )
            if not isinstance(rows, list):
                raise ValueError("Missing file list")
            if not rows:
                break
            for row in rows:
                name = safe_name(row["fileName"])
                relative = prefix + name
                if relative in seen:
                    raise FetchError(f"Repeated metadata entry: {relative}")
                seen.add(relative)
                if row["dir"]:
                    if row["path"] != path + "/" + name:
                        raise ValueError("Unexpected folder path")
                    pending.append((row["path"], relative + "/"))
                else:
                    fid, size = row["id"], int(row["size"])
                    if not isinstance(fid, str) or not fid or size < 0:
                        raise ValueError("Invalid file metadata")
                    result.append(File(relative, fid, size, download_url(fid)))
            last = rows[-1]
            offset = int(last.get("index", offset + len(rows) - 1)) + 1
            count = last.get("parentFileCount")
            if count is not None and offset >= int(count):
                break
            if count is None and len(rows) < PAGE:
                break
    return result
