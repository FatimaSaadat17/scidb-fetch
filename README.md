<p align="center">
  <img src="assets/logo.png" width="128" alt="Purple butterfly with a download arrow">
</p>

<h1 align="center">scidb-fetch</h1>

Download files from [Science Data Bank](https://www.scidb.cn/) using a DOI,
dataset ID or dataset link. You can preview the file list, choose what to
download and resume an interrupted transfer.

**Requires Python 3.12 or newer.** Choose where you want to save your files.

- [On your Mac](#download-on-your-mac) — use Terminal to save files locally.
- [In Google Drive](#download-to-google-drive-with-colab) — use a Colab notebook to download directly to Drive.
- [In a Python script or notebook](#use-the-python-api) — use an existing installation.

The examples use [RCLD](https://doi.org/10.57760/sciencedb.32459), a landslide
image dataset. Version 2 contains one archive, `RCLD.rar` (546 MiB). You can
download and verify it without installing a RAR extractor.

## Install the GitHub release

With a Python 3.12+ virtual environment active, run these commands from any
folder. If you use this method, skip the local installation in step 1.

```sh
python -m pip install "https://github.com/FatimaSaadat17/scidb-fetch/releases/download/v1.0.0/scidb_fetch-1.0.0-py3-none-any.whl"
scidb-fetch --help
```

## Colab quickstart

If you already installed the package in Colab and mounted Drive, run this
cell to save the V2 archive. Otherwise, follow the [full Colab setup](#download-to-google-drive-with-colab).

```python
from scidb_fetch import fetch
dataset = "https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2"
paths = fetch(dataset, files=["RCLD.rar"], out_dir="/content/drive/MyDrive/scidb-fetch-test", extract=False)
```

## Download on your Mac

### 1. Set up your terminal

**Already installed in `myvenv`?** Open Terminal in your test folder and run
the commands below. If you see the help menu, [skip to the file list](#2-preview-the-files).

```sh
source myvenv/bin/activate
scidb-fetch --help
```

**First time here?** Open the `scidb-fetch` folder in VS Code and choose
**Terminal → New Terminal**. Run `ls` and check that you see `pyproject.toml`.
Then run these commands. If you use Python 3.12, replace `python3.13` with
`python3.12`.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install .
scidb-fetch --help
```

You only need to install once. Each time you open a new terminal, return
to the same folder and run the `source` command for your environment.

### 2. Preview the files

This command lists the files without downloading them.

```sh
scidb-fetch 10.57760/sciencedb.32459 --list
```

Each row shows the filename, size in bytes and file ID. For RCLD V2, expect
this row.

```text
RCLD.rar    572338873    3504699258b89e5d799f3dbf88218f02
```

A DOI usually points to the latest release. The download below selects V2
explicitly so the file matches the checksum in step 4.

### 3. Download the archive

```sh
dataset="https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2"
scidb-fetch "$dataset" --file "RCLD.rar" --out ./data/scidb-fetch-test
```

The folder `./data/scidb-fetch-test` is relative to **where you ran the
command**. For example, if you started in `~/Desktop/test`, the file will be
in `~/Desktop/test/data/scidb-fetch-test`. Run `pwd` to see your current folder.

If the transfer stops, rerun both lines from the same folder. The downloader
uses `RCLD.rar.part` to resume and renames it to `RCLD.rar` when complete.

### 4. Check the download

```sh
md5 -q ./data/scidb-fetch-test/RCLD.rar
```

Compare the result with the MD5 checksum ScienceDB provides for **RCLD V2**.

```text
f14cb6dd2b33999f0d7387adf0417b62
```

If the values match, open the folder in Finder.

```sh
open ./data/scidb-fetch-test
```

If they differ, leave the archive unopened. Repeat step 3 with a new output
folder and check the new copy. To unpack a verified archive, use a RAR app
or follow [Extract an archive](#extract-an-archive).

## Download to Google Drive with Colab

Colab runs on a separate computer. You'll upload the small **package** once
per runtime. Colab then downloads the **dataset** directly from ScienceDB
to your mounted Drive. Your Mac's partial downloads stay on your Mac.

### 1. Prepare the installer on your Mac

Open Terminal in the project folder containing `pyproject.toml`. Run these
commands to create a ZIP containing the package source and its metadata.

```sh
mkdir -p data
zip data/scidb-fetch-source.zip pyproject.toml PYPI.md README.md src/scidb_fetch/*.py
```

### 2. Install the package in Colab

Open a [new Colab notebook](https://colab.research.google.com/#create=true)
with Python 3.12 or newer. Run each Python block in a separate cell with
**Shift+Enter**. When prompted, select `scidb-fetch-source.zip` from the
project's `data` folder.

```python
import subprocess
import sys
from google.colab import files

installer, = files.upload()
subprocess.run([sys.executable, "-m", "pip", "install", installer], check=True)
```

### 3. Preview the archive

```python
from scidb_fetch import fetch, list_files

dataset = "https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2"
for item in list_files(dataset):
    print(item.name, item.size)
```

Check that you see `RCLD.rar 572338873` before continuing.

### 4. Connect Drive and download

Choose your Google account and approve the request to mount Drive.

```python
from google.colab import drive

drive.mount("/content/drive")
folder = "/content/drive/MyDrive/scidb-fetch-test"
paths = fetch(dataset, files=["RCLD.rar"], out_dir=folder, extract=False)
archive = paths[0]
print(archive)
```

Look in **My Drive → scidb-fetch-test → RCLD.rar**. If Colab resets, repeat
steps 2–4. Keep the same Drive folder to resume the transfer.

### 5. Verify the archive

```python
import hashlib

with archive.open("rb") as stream:
    checksum = hashlib.file_digest(stream, "md5").hexdigest()

if checksum != "f14cb6dd2b33999f0d7387adf0417b62":
    raise ValueError("Checksum mismatch. Retry step 4 in a new Drive folder.")
print("Verified", archive)
```

### 6. Unpack the files if you need them

Run this cell once after verification. Allow extra Drive space for the
extracted files. The original archive stays in Drive.

```python
!apt-get update -qq && apt-get install -y unrar
paths = fetch(dataset, files=["RCLD.rar"], out_dir=folder, extract=True)
print(paths[0])
```

The extracted files appear in **My Drive → scidb-fetch-test → RCLD.rar.extracted**.

## Use the Python API

In a notebook, select the Python environment where you installed the package.
Use `scidb-fetch` in Terminal and `scidb_fetch` in Python imports.

```python
from scidb_fetch import fetch, list_files

dataset = "10.57760/sciencedb.32459"
for item in list_files(dataset):
    print(item.name, item.size, item.file_id)
```

To download, pass the exact name shown in the listing. The result is a list
of paths to the saved files or extracted folders.

```python
paths = fetch(dataset, files=["RCLD.rar"], out_dir="./data", extract=False)
print(paths[0])
```

## Choose another dataset

Replace the first argument to `scidb-fetch` or the Python variable `dataset`
with any of these inputs. Quote URLs in Terminal so the shell keeps the
entire address together.

| Input | Example |
| --- | --- |
| DOI | `10.57760/sciencedb.32459` |
| DOI link | `https://doi.org/10.57760/sciencedb.32459` |
| Dataset ID | `15748f2b0c16481899953f71e2665ca1` |
| Link to a specific version | `https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2` |

Run `--list` first. Copy each path exactly, including folder names and spaces.
Repeat `--file` to select several files. **Omitting `--file` downloads the entire
dataset.** The same applies if you omit `files` in Python.

If the DOI fails, open the dataset page in your browser. Copy the value
after `dataSetId=` up to the next `&`, or use the full ScienceDB link.
By default, the package selects the highest numbered version.

A **file ID** identifies one file. If you already have its ID or download
URL, you can skip the dataset lookup. Supply one local filename with its
extension. For example, this downloads the same RCLD V2 archive.

```sh
scidb-fetch --file-id 3504699258b89e5d799f3dbf88218f02 --file RCLD.rar --out ./data
```

For a direct URL, replace `--file-id` and its value with `--download-url "URL"`.
In Python, use `fetch(file_id="FILE_ID", files=["sample.zip"], extract=False)`
or replace `file_id` with `download_url`.

## Extract an archive

| Goal | Terminal | Python |
| --- | --- | --- |
| Save the archive only | Default | `extract=False` |
| Extract and keep the archive | `--extract` | Default |
| Delete the archive after successful extraction | `--extract --cleanup` | `extract=True, cleanup=True` |

ZIP, TAR, TAR.GZ and TGZ work with Python alone. RAR requires `unrar` on
your PATH. With that tool installed, repeat the download command with
`--extract`. The package reuses a matching download and creates a folder
named `<archive>.extracted` beside it. Only extract files you trust.

## Troubleshooting

| What happened? | What to do |
| --- | --- |
| `command not found: scidb-fetch` | Activate the environment you installed into. Run `python -m pip show scidb-fetch` to check the installation. |
| pip cannot find a `.whl` file | Use the full path to the wheel. See [Install from another folder](#install-from-another-folder). |
| The download restarted | Keep the same output folder and filename. If the server ignores resume requests, the download starts over. |
| A download finished immediately | The package reuses files of the expected size. It does not check their contents automatically. Use a new folder for each dataset version. |
| The extraction folder already exists | Check the existing files first. To extract a second copy, choose a new output folder. |
| Insufficient disk space | Free enough space for the download and the unpacked files. The downloader checks the transfer size when known. |
| Access denied | Check the dataset's permissions. For services that accept bearer tokens, set `SCIDB_TOKEN` in your shell or pass `token=` in Python. Some datasets require separate approval. |

## Install from another folder

If you already have a virtual environment, activate it and give pip the
full path to the project folder. For example, with the project in
`~/Desktop/Projects/scidb-fetch` and your environment in `~/Desktop/test/myvenv`,
these commands work from any folder.

```sh
source "$HOME/Desktop/test/myvenv/bin/activate"
python -m pip install "$HOME/Desktop/Projects/scidb-fetch"
scidb-fetch --help
```

If you have a built wheel, you can install it instead. Replace the path
below with the actual location of your `.whl` file.

```sh
python -m pip install "$HOME/Desktop/Projects/scidb-fetch/dist/scidb_fetch-1.0.0-py3-none-any.whl"
```

## Development and packaging

Run these commands from the folder containing `pyproject.toml` with your
virtual environment active. The tests use mocked HTTP responses and RAR
extraction, so they won't download any datasets.

```sh
python -m pip install -e '.[test]'
python -m pytest -q
```

To build and check a release, run the following commands. The last line
prints the full path to the wheel.

```sh
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
ls "$PWD"/dist/*.whl
```

See [the PyPI description](PYPI.md) for the instructions that accompany a
published release.
