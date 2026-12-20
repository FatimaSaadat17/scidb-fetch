<p align="center">
  <img src="assets/logo.png" width="128" alt="Purple butterfly with a download arrow">
</p>

<h1 align="center">scidb-fetch</h1>

Stream selected files from Science Data Bank to local storage. Requires Python
3.12+ and uses only requests and tqdm at runtime.

## Google Colab quickstart

With the project checked out at `/content/scidb-fetch`, replace the ID and
filename with your dataset's values. This example installs RAR support too.

```python
!pip install -q /content/scidb-fetch && apt-get install -y unrar
from scidb_fetch import fetch
paths = fetch("DATASET_ID", files=["Hard Soil.rar"], out_dir="/content/data", extract=True, cleanup=True)
```

## Local setup and tests

Run from the project root in a virtual environment.

```sh
pip install -e .
pip install pytest
python -m pytest -q
```

The tests mock HTTP and unrar. You can also install the package and pytest
together with `pip install -e '.[test]'`.

## CLI

```sh
scidb-fetch 74e19c3ef7fd46d38c3ada42e7576f21 --list
scidb-fetch DATASET_ID --file "Hard Soil.rar" --out /content/data --extract --cleanup
```

The listing prints relative path, bytes and file ID. Repeat `--file` for
multiple paths. Omitting it downloads **all files**. The CLI extracts only
with `--extract`. Quote full detail URLs, especially those containing `&`.

## Python

```python
from scidb_fetch import fetch, list_files

dataset = "https://www.scidb.cn/en/detail?dataSetId=74e19c3ef7fd46d38c3ada42e7576f21"
items = list_files(dataset)
smallest = min(items, key=lambda item: item.size)
print(smallest.name, smallest.file_id, smallest.size, smallest.url)
paths = fetch(dataset, files=[smallest.name], out_dir="./data")
```

The client selects the highest numbered version unless the URL specifies
`&version=V1` or another version. Python defaults to `extract=True` and
`cleanup=False`. The result is a list of local file or extraction paths.

If metadata is unavailable, pass a file ID or direct download URL with one
local filename, including its extension.

```python
fetch(file_id="FILE_ID", files=["sample.zip"])
fetch(download_url="https://example.org/sample.zip", files=["sample.zip"])
```

The corresponding CLI options are `--file-id` and `--download-url`, each
paired with `--file`. For services accepting bearer authentication, pass
`token=` to either Python function or set `SCIDB_TOKEN` for the CLI. Tokens
are sent only to the ScienceDB API and download hosts over HTTPS. Restricted
datasets may require separate access approval or interactive login.

## Storage and recovery

- Rerun the same command to resume a sibling `.part` file. Servers ignoring
  Range cause a restart. Existing files matching the listed size are reused.
  Use a fresh directory when changing datasets or versions. File contents
  are not checksummed.
- Free space is checked per download when the size is known. Allow additional
  room for unpacking. Only extract trusted archives.
- ZIP, TAR, TAR.GZ, TGZ and RAR unpack into a sibling directory named
  `<archive>.extracted`. Existing extraction directories are preserved and
  cause an error. Cleanup deletes the archive only after extraction succeeds.
  RAR requires `unrar` on PATH. In Colab run `!apt-get install -y unrar`.
