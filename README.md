<p align="center">
  <img src="assets/logo.png" width="128" alt="Purple butterfly with a download arrow">
</p>

<h1 align="center">scidb-fetch</h1>

Download selected Science Data Bank files by DOI, dataset ID or detail URL.
Requires Python 3.12+ and uses requests and tqdm.

## Install the package

To try a local build without publishing, run these commands from the
project root in a Python 3.12+ virtual environment.

```sh
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
python -m pip install dist/scidb_fetch-0.1.0-py3-none-any.whl
scidb-fetch --help
```

After publication, install with `python -m pip install scidb-fetch` or
`%pip install scidb-fetch` in Colab. With the package installed, skip
step 1 of either walkthrough. See [the PyPI overview](PYPI.md) for a short example.

## First download · RCLD

Choose **one** route. [On your Mac](#on-your-mac) saves to this project.
[In Google Colab](#in-google-colab) saves straight to Google Drive.
Both use [the RCLD dataset](https://doi.org/10.57760/sciencedb.32459).
Its V2 release contains one **RAR** archive, about 546 MiB.
You can download and verify it without installing an extractor.

### On your Mac

**1. Install once.** Open this project's folder in VS Code, then select
**Terminal → New Terminal**. Run these lines from the folder containing
`pyproject.toml`. Use `python3.12` in the first line if you have 3.12 instead.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

In a new terminal, run `source .venv/bin/activate` again before using the CLI.

**2. Check the file list.** This only requests metadata.

```sh
scidb-fetch 10.57760/sciencedb.32459 --list
```

Expect a filename, byte count and file ID. If the listing has changed,
use the [pinned V2 link](#other-inputs) in place of the DOI for this exercise.

```text
RCLD.rar    572338873    3504699258b89e5d799f3dbf88218f02
```

**3. Download.** This is the first command that transfers dataset content.

```sh
scidb-fetch 10.57760/sciencedb.32459 --file RCLD.rar --out data/scidb-fetch-test
```

The progress bar may start above zero if a previous run left
`data/scidb-fetch-test/RCLD.rar.part`. Rerun the same command after an
interruption. When complete, the file becomes `RCLD.rar`.

**4. Verify the result.** Compare this output with ScienceDB's V2 MD5
checksum, `f14cb6dd2b33999f0d7387adf0417b62`.

```sh
md5 -q data/scidb-fetch-test/RCLD.rar
open data/scidb-fetch-test
```

If it matches, your download succeeded. If it differs, stop and check the
version. Retry V2 in a fresh folder to avoid reusing an incorrect file.
To unpack, use a RAR-compatible archive app or rerun step 3 with
`--extract` if `unrar` is installed. Leave off `--cleanup` to keep the archive.

### In Google Colab

**1. Bring the package into Colab.** From the project folder on your Mac,
run this once in Terminal. It packages the current source, including local
edits, and excludes your dataset and Git history.

```sh
mkdir -p data
zip data/scidb-fetch-source.zip README.md pyproject.toml src/scidb_fetch/*.py
```

Open a [new Colab notebook](https://colab.research.google.com/#create=true)
with a Python 3.12+ runtime. Paste each Python block below into a separate
code cell and press **Shift+Enter** to run it. In the first cell, choose
`scidb-fetch-source.zip` from your project's `data` folder. Only the small package
needs uploading. No GitHub token is required.

```python
from google.colab import files
import subprocess, sys
source, = files.upload()
subprocess.run([sys.executable, "-m", "pip", "install", "-q", source], check=True)
```

**2. Check the listing before downloading.** This cell accepts the DOI link
or the dataset ID below. It stops if the file differs from the V2 example.

```python
from scidb_fetch import list_files, fetch

dataset = "https://doi.org/10.57760/sciencedb.32459"
item, = list_files(dataset)
print(item.name, item.size, item.file_id)
assert item.file_id == "3504699258b89e5d799f3dbf88218f02", "Use the pinned V2 link below"
```

**3. Mount Drive and download.** Approve the Google account prompt.
This starts a separate transfer from ScienceDB to your Drive. A partial
file on your Mac stays on your Mac.

```python
from google.colab import drive
drive.mount("/content/drive")
folder = "/content/drive/MyDrive/scidb-fetch-test"
archive, = fetch(dataset, files=[item.name], out_dir=folder, extract=False)
print(archive)
```

**4. Verify the saved file.** Look for **My Drive → scidb-fetch-test → RCLD.rar**.

```python
import hashlib
with archive.open("rb") as stream:
    checksum = hashlib.file_digest(stream, "md5").hexdigest()
assert checksum == "f14cb6dd2b33999f0d7387adf0417b62", "Check the version and retry in a fresh folder"
print("Verified", archive)
```

**5. Optional extraction.** Allow extra Drive space. Run once after verification.
The package reuses the downloaded file and keeps the original archive.

```python
!apt-get update -qq && apt-get install -y unrar
paths = fetch(dataset, files=[item.name], out_dir=folder, extract=True, cleanup=False)
print(paths[0])
```

Open **My Drive → scidb-fetch-test → RCLD.rar.extracted** to find the files.
If the runtime resets, repeat steps 1–4 using the same Drive folder.

## Other inputs

Use any of these as the first CLI argument or as the Python `dataset` value.
If DOI resolution fails, use the dataset ID directly. For another dataset,
open its ScienceDB page and copy the value after `dataSetId=` up to the next
`&`. Run `--list` first and replace `RCLD.rar` with an exact listed path.

| Input | Example |
| --- | --- |
| DOI | `10.57760/sciencedb.32459` |
| DOI link | `https://doi.org/10.57760/sciencedb.32459` |
| Dataset ID | `15748f2b0c16481899953f71e2665ca1` |
| Pinned V2 link | `https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2` |

Quote URLs in the shell. DOI lookup works when the registry provides a
ScienceDB URL containing `dataSetId`. A file ID identifies one file within
a dataset. Use it with `--file-id` only.

## Three-line Colab quickstart

After installation and mounting Drive, this downloads and extracts V2.
Install `unrar` first as shown above.

```python
from scidb_fetch import fetch
dataset = "https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2"
paths = fetch(dataset, files=["RCLD.rar"], out_dir="/content/drive/MyDrive/scidb-fetch-test", extract=True)
```

## Options and troubleshooting

Repeat `--file` for multiple paths. Omitting it downloads **all files**.
The CLI extracts only with `--extract`. Python defaults to `extract=True`
and `cleanup=False` and returns a list of paths. Both select the highest
numbered version unless the URL specifies a version.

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
  Use a fresh directory when changing datasets or versions. The checksum
  comparison in the walkthrough is a separate manual check.
- Free space is checked per download when the size is known. Allow additional
  room for unpacking. Only extract trusted archives.
- ZIP, TAR, TAR.GZ, TGZ and RAR unpack into a sibling directory named
  `<archive>.extracted`. Existing extraction directories are preserved and
  cause an error. Cleanup deletes the archive only after extraction succeeds.
  RAR requires `unrar` on PATH. In Colab run `!apt-get install -y unrar`.

## Run the offline tests

With the virtual environment active, run the following from the project root.
The tests mock HTTP and unrar.

```sh
python -m pip install -e '.[test]'
python -m pytest -q
```
