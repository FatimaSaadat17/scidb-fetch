"""Offline tests for the public API, CLI and streaming behavior."""

import sys
from unittest.mock import MagicMock, Mock

import pytest
import requests

from scidb_fetch import FetchError, fetch, list_files
from scidb_fetch.cli import main


def response(data=None, status=200, body=b"abc", **headers):
    r = MagicMock(status_code=status, headers=headers)
    r.__enter__.return_value = r
    r.json.return_value = {"code": 20000, "data": data}
    r.iter_content.return_value = [body]
    return r


@pytest.fixture
def http(monkeypatch):
    get, post = Mock(), Mock()
    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", post)
    get.return_value = response({"list": [{"version": "V2"}, {"version": "V10"}]})
    post.return_value = response([row("a.zip"), row("Hard Soil.rar")])
    return get, post


def row(name):
    return dict(fileName=name, dir=False, id="id-" + name, size=3)


def test_listing(http):
    get, post = http
    post.side_effect = [
        response(
            [
                dict(
                    fileName="dir",
                    dir=True,
                    path="/V10/dir",
                    index=0,
                    parentFileCount=2,
                )
            ]
        ),
        response([row("sample")]),
        response([row("nested")]),
    ]
    files = list_files("https://www.scidb.cn/en/detail?dataSetId=abc")
    assert get.call_args.kwargs["params"] == {"dataSetId": "abc"}
    assert post.call_args_list[1].kwargs["json"]["lastIndex"] == 1
    assert post.call_args.kwargs["json"]["path"] == "/V10/dir"
    assert [f.name for f in files] == ["sample", "dir/nested"]
    assert files[0].url == "https://china.scidb.cn/download?fileId=id-sample"


@pytest.mark.parametrize("status", [200, 401, 403])
def test_metadata_errors(http, status):
    http[0].return_value = response({}, status)
    with pytest.raises(FetchError):
        list_files("abc")


def test_cli(http, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["scidb-fetch", "abc", "--list"])
    main()
    assert "Hard Soil.rar\t3\tid-Hard Soil.rar" in capsys.readouterr().out


@pytest.mark.parametrize("resume", [True, False])
def test_select_and_resume(http, tmp_path, resume):
    get, _ = http
    stream = (
        response(status=206, body=b"bc", **{"Content-Range": "bytes 1-2/3"})
        if resume
        else response()
    )
    get.side_effect = [get.return_value, stream]
    (tmp_path / "Hard Soil.rar.part").write_bytes(b"a")
    (path,) = fetch("abc", ["Hard Soil.rar"], tmp_path, extract=False)
    assert get.call_args.kwargs["headers"]["Range"] == "bytes=1-"
    assert path.read_bytes() == b"abc"
    assert list(tmp_path.iterdir()) == [path]


def test_disk_check(http, tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.disk_usage", lambda path: Mock(free=1))
    r = response(**{"Content-Length": "3"})
    http[0].return_value = r
    with pytest.raises(FetchError, match="disk"):
        fetch(files=["test"], out_dir=tmp_path, file_id="x")
    r.iter_content.assert_not_called()


def test_direct(http, tmp_path):
    get, post = http
    get.return_value = response()
    (path,) = fetch(
        download_url="https://example.org/a",
        files=["a"],
        token="secret",
        out_dir=tmp_path,
    )
    assert path.read_bytes() == b"abc"
    assert "Authorization" not in get.call_args.kwargs["headers"]
    post.assert_not_called()


def test_short_and_wrong_range(http, tmp_path):
    get, _ = http
    get.side_effect = [
        response(body=b"a", **{"Content-Length": "3"}),
        response(status=206, body=b"abc", **{"Content-Range": "bytes 0-2/3"}),
    ]
    for error in ("Incomplete", "range"):
        with pytest.raises(FetchError, match=error):
            fetch(file_id="x", files=["test"], out_dir=tmp_path)
        assert (tmp_path / "test.part").read_bytes() == b"a"


def test_unknown_file(http, tmp_path):
    with pytest.raises(FetchError, match="Unknown"):
        fetch("abc", ["missing"], tmp_path)
    assert http[0].call_count == 1


def test_json_dataset(http, tmp_path):
    http[0].return_value = response(body=b"[]", **{"Content-Type": "application/json"})
    (path,) = fetch(files="data.json", file_id="x", out_dir=tmp_path)
    assert path.read_bytes() == b"[]"


def test_reject_unsafe_name(http, tmp_path):
    http[1].return_value = response([row("../escape")])
    with pytest.raises(FetchError, match="Invalid file name"):
        fetch("abc", out_dir=tmp_path)


def doi_response(url):
    r = response()
    r.json.return_value = {"values": [{"type": "URL", "data": {"value": url}}]}
    return r


@pytest.mark.parametrize("prefix", ["", "https://doi.org/", "doi: "])
def test_doi_listing(http, prefix):
    get, post = http
    get.side_effect = [
        doi_response("https://www.scidb.cn/detail?dataSetId=abc"),
        get.return_value,
    ]
    files = list_files(prefix + "10.57760/sciencedb.32459", token="private")
    lookup, versions = get.call_args_list
    assert lookup.args == ("https://doi.org/api/handles/10.57760/sciencedb.32459",)
    assert "headers" not in lookup.kwargs
    assert versions.kwargs["params"] == {"dataSetId": "abc"}
    assert files[0].name == "a.zip"


@pytest.mark.parametrize(
    "result",
    [
        requests.Timeout(),
        response(),
        doi_response("https://example.org/?dataSetId=abc"),
    ],
)
def test_unresolved_doi(http, result):
    get, post = http
    get.side_effect = [result]
    with pytest.raises(FetchError, match="dataSetId"):
        list_files("10.57760/sciencedb.32459")
    post.assert_not_called()


def test_cli_doi_download(http, monkeypatch, tmp_path):
    get, post = http
    get.side_effect = [
        doi_response("https://www.scidb.cn/detail?dataSetId=abc&version=V2"),
        response(),
    ]
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "scidb-fetch",
            "10.57760/sciencedb.32459",
            "--file",
            "a.zip",
            "--out",
            str(tmp_path),
        ],
    )
    main()
    assert post.call_args.kwargs["json"]["version"] == "V2"
    assert (tmp_path / "a.zip").read_bytes() == b"abc"
