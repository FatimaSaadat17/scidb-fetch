"""Shared file metadata and validation."""

from dataclasses import dataclass


class FetchError(RuntimeError):
    """Metadata, transfer or extraction failed."""


@dataclass(frozen=True)
class File:
    """A dataset-relative name, identifier, byte count and source URL."""

    name: str
    file_id: str | None
    size: int | None
    url: str


def safe_name(name: str) -> str:
    """Validate a single filename supplied by the service."""
    if (
        not isinstance(name, str)
        or name in ("", ".", "..")
        or any(c in name for c in "/\\\0:")
    ):
        raise FetchError(f"Invalid file name: {name!r}")
    return name
