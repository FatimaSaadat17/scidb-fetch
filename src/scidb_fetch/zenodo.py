"""Public Zenodo records. ScienceDB credentials never go to this provider."""

import re
from urllib.parse import urlsplit

import requests

from ._common import FetchError, File, safe_name

API = "https://zenodo.org/api/records"
USER_AGENT = "scidb-fetch/1.1 (+https://github.com/FatimaSaadat17/scidb-fetch)"


def record_id(value: str) -> str | None:
    """Recognize Zenodo identifiers without claiming bare ScienceDB IDs."""
    match = re.fullmatch(r"(?:10\.5281/zenodo\.|zenodo:)([0-9]+)/?", value, re.I)
    if match:
        return match[1]
    parts = urlsplit(value)
    if parts.hostname in {"zenodo.org", "www.zenodo.org"}:
        match = re.fullmatch(r"/(?:api/)?records?/([0-9]+)/?", parts.path)
        if match:
            return match[1]
        raise ValueError(
            "Use a Zenodo record URL such as https://zenodo.org/records/2547339"
        )
    if value.lower().startswith(("zenodo:", "10.5281/zenodo.")):
        raise ValueError("Expected a numeric Zenodo record ID")
    return None


def list_files(record: str) -> list[File]:
    """Return the files of a public record, following version redirects."""
    with requests.get(
        f"{API}/{record}", headers={"User-Agent": USER_AGENT}, timeout=30
    ) as response:
        if response.status_code in (404, 410):
            raise FetchError(f"Zenodo record {record} was not found or was removed.")
        if response.status_code in (401, 403):
            raise FetchError("Zenodo denied access. Check that the record is public.")
        if response.status_code == 429:
            raise FetchError("Zenodo rate limit reached. Wait before retrying.")
        response.raise_for_status()
        try:
            data = response.json()
            if data.get("metadata", {}).get("access_right") in (
                "restricted",
                "closed",
                "embargoed",
            ):
                raise FetchError("Zenodo files are not publicly accessible.")
            rows = data.get("files")
            if rows is None or rows == []:
                raise FetchError("This Zenodo record has no public files.")
            if not isinstance(rows, list):
                raise ValueError
            result = {}
            for row in rows:
                name = safe_name(row["key"])
                url = row["links"]["self"]
                size = row["size"]
                fid = row["id"]
                parts = urlsplit(url)
                if (
                    parts.scheme != "https"
                    or parts.netloc != "zenodo.org"
                    or not parts.path.startswith("/api/records/")
                    or not isinstance(fid, str)
                    or not fid
                    or type(size) is not int
                    or size < 0
                    or name in result
                ):
                    raise ValueError
                result[name] = File(name, fid, size, url)
            return list(result.values())
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise FetchError(
                f"Unexpected Zenodo metadata for record {record}."
            ) from exc
