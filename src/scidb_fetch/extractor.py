"""Extract each archive into its own directory."""

import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path

from .client import FetchError


def extract_archive(path: Path, cleanup: bool = False) -> Path:
    """Return the extracted directory, or the original non-archive path."""
    suffix = next(
        (
            s
            for s in (".tar.gz", ".tgz", ".tar", ".zip", ".rar")
            if path.name.lower().endswith(s)
        ),
        None,
    )
    if suffix is None:
        return path
    dest = path.with_name(path.name + ".extracted")
    if dest.exists():
        raise FetchError(f"Extraction directory exists: {dest}")
    try:
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            if suffix == ".rar":
                binary = shutil.which("unrar")
                if not binary:
                    raise FetchError(
                        "Missing unrar. In Colab run !apt-get install -y unrar"
                    )
                subprocess.run(
                    [binary, "x", "-p-", "-o-", str(path.resolve()), temp + "/"],
                    check=True,
                )
            elif suffix == ".zip":
                with zipfile.ZipFile(path) as archive:
                    archive.extractall(temp)
            else:
                with tarfile.open(path) as archive:
                    for member in archive:
                        if not (member.isfile() or member.isdir()):
                            raise FetchError(f"Unsupported tar member: {member.name}")
                        archive.extract(member, temp, filter="data")
            Path(temp).rename(dest)
    except (tarfile.TarError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        raise FetchError(f"Cannot extract {path}: {exc}") from exc
    if cleanup:
        path.unlink()
    return dest
