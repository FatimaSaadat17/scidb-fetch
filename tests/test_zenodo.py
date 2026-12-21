"""Exercise Zenodo routing and Colab storage without network access."""

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
import requests

import scidb_fetch
from scidb_fetch import FetchError, fetch, fetch_to_drive, list_files
from scidb_fetch.cli import main

URL = "https://zenodo.org/api/records/42/files/example.txt/content"
ROW = {"key": "example.txt", "id": "uuid", "size": 3, "links": {"self": URL}}


def response(status=200):
    r = MagicMock(status_code=status, headers={})
    r.__enter__.return_value = r
    r.json.return_value = {"files": [ROW]}
    r.iter_content.return_value = [b"abc"]
    return r


@pytest.fixture
def http(monkeypatch):
    get = Mock(return_value=response())
    monkeypatch.setattr(requests, "get", get)
    return get


@pytest.mark.parametrize(
    "dataset",
    [
        "zenodo:42",
        "10.5281/zenodo.42",
        "doi: 10.5281/zenodo.42",
        "https://doi.org/10.5281/zenodo.42",
        "https://zenodo.org/record/42",
        "https://zenodo.org/records/42/?preview=1",
        "https://zenodo.org/api/records/42",
    ],
)
def test_zenodo_inputs(http, dataset):
    (item,) = list_files(dataset, token="scidb-only")
    assert item == scidb_fetch.File("example.txt", "uuid", 3, URL)
    assert http.call_args.args == ("https://zenodo.org/api/records/42",)
    assert "Authorization" not in http.call_args.kwargs["headers"]


def test_cli_select_resume(http, monkeypatch, tmp_path):
    http.return_value.json.return_value["files"].append(dict(ROW, key="skip.txt"))
    stream = response(206)
    stream.headers = {"Content-Range": "bytes 1-2/3"}
    stream.iter_content.return_value = [b"bc"]
    http.side_effect = [http.return_value, stream]
    (tmp_path / "example.txt.part").write_bytes(b"a")
    monkeypatch.setenv("SCIDB_TOKEN", "private")
    monkeypatch.setattr(
        sys,
        "argv",
        ["scidb-fetch", "zenodo:42", "--file", "example.txt", "--out", str(tmp_path)],
    )
    main()
    assert http.call_args.args == (URL,)
    assert http.call_args.kwargs["headers"]["Range"] == "bytes=1-"
    assert "Authorization" not in http.call_args.kwargs["headers"]
    assert (tmp_path / "example.txt").read_bytes() == b"abc"
    assert not (tmp_path / "skip.txt").exists()


@pytest.mark.parametrize(
    "data",
    [
        {"metadata": {"access_right": "restricted"}, "files": [ROW]},
        {"files": []},
        {"files": [{}]},
        {"files": [ROW, ROW]},
        {"files": [dict(ROW, key="../escape")]},
        {"files": [dict(ROW, links={"self": "https://example.org/other"})]},
    ],
)
def test_reject_invalid_metadata(http, data, tmp_path):
    http.return_value.json.return_value = data
    with pytest.raises(FetchError):
        fetch("zenodo:42", out_dir=tmp_path)
    assert http.call_count == 1


@pytest.mark.parametrize("status", [403, 404, 410, 429])
def test_record_errors(http, status):
    http.return_value.status_code = status
    with pytest.raises(FetchError, match="Zenodo"):
        list_files("zenodo:42")


def test_drive_mount(http, tmp_path, monkeypatch):
    drive = Mock()
    monkeypatch.setitem(sys.modules, "google.colab", SimpleNamespace(drive=drive))
    monkeypatch.setattr(scidb_fetch, "_DRIVE_MOUNT", tmp_path)
    with pytest.raises(FetchError, match="not mounted"):
        fetch_to_drive("zenodo:42")
    http.assert_not_called()
    (tmp_path / "MyDrive").mkdir()
    (path,) = fetch_to_drive("zenodo:42", files=["example.txt"], folder="research/demo")
    drive.mount.assert_called_with(str(tmp_path))
    assert path == tmp_path / "MyDrive/research/demo/example.txt"
    assert path.read_bytes() == b"abc"


@pytest.mark.parametrize("folder", ["../outside", "/tmp/other"])
def test_invalid_drive_folder(folder):
    with pytest.raises(ValueError):
        fetch_to_drive("zenodo:42", folder=folder)
