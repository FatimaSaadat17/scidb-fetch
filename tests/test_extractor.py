import tarfile
import zipfile
from unittest.mock import Mock

import pytest

from scidb_fetch import FetchError
from scidb_fetch.extractor import extract_archive


@pytest.mark.parametrize("suffix", [".zip", ".tar", ".tar.gz", ".tgz"])
def test_cleanup(tmp_path, suffix):
    path = tmp_path / ("test" + suffix)
    source = tmp_path / "file"
    source.write_bytes(b"abc")
    if suffix == ".zip":
        with zipfile.ZipFile(path, "w") as archive:
            archive.write(source, "file")
    else:
        with tarfile.open(path, "w" if suffix == ".tar" else "w:gz") as archive:
            archive.add(source, "file")
    dest = extract_archive(path, cleanup=True)
    assert (dest / "file").read_bytes() == b"abc"
    assert not path.exists()


def test_unsafe_tar(tmp_path):
    path = tmp_path / "test.tar"
    with tarfile.open(path, "w") as archive:
        archive.addfile(tarfile.TarInfo("../escape"))
    with pytest.raises(FetchError):
        extract_archive(path, cleanup=True)
    assert path.exists() and not (tmp_path / "escape").exists()


def test_unrar(tmp_path, monkeypatch):
    path = tmp_path / "a.rar"
    path.touch()
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(FetchError, match="apt-get install -y unrar"):
        extract_archive(path, cleanup=True)
    assert path.exists()
    run = Mock()
    monkeypatch.setattr("shutil.which", lambda name: "/bin/unrar")
    monkeypatch.setattr("subprocess.run", run)
    extract_archive(path)
    assert run.call_args.args[0][:2] == ["/bin/unrar", "x"]
    assert path.exists()
