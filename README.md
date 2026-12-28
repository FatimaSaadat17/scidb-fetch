<p align="center">
  <img src="assets/logo.png" width="128" alt="Purple butterfly with a download arrow">
</p>

<h1 align="center">scidb-fetch</h1>

<p align="center">
  <a href="https://pypi.org/project/scidb-fetch/">View scidb-fetch on PyPI</a>
</p>

Download selected files from [Science Data Bank](https://www.scidb.cn/) and
[Zenodo](https://zenodo.org/) to your computer or Google Drive. Preview files,
resume interrupted transfers and extract archives from Python or the command line.

> **Work in progress · v1.2.0.dev1**
>
> This checkout adds an optional research dashboard. The downloader still works
> on its own. The preview has not been published to PyPI.

## Choose where to start

- [Install the downloader](#install) from PyPI for Python 3.12 or newer.
- [Try the research dashboard](#research-dashboard-preview) from this repository to find papers by dataset or PDF.
- [Test the Electron app on macOS](desktop/README.md) with a bundled Python backend.
- [Try Zenodo locally or in Colab](#try-zenodo) — download a small PDF before trying a large dataset.
- [On your Mac](#download-on-your-mac) — use Terminal to save files locally.
- [In Google Drive](#download-to-google-drive-with-colab) — use a Colab notebook to download directly to Drive.
- [In a Python script or notebook](#use-the-python-api) — use an existing installation.

The ScienceDB examples use [RCLD](https://doi.org/10.57760/sciencedb.32459), a landslide
image dataset. Version 2 contains one archive, `RCLD.rar` (546 MiB). You can
download and verify it without installing a RAR extractor.

## Install

With Python 3.12 or newer, run this in your virtual environment.

```sh
python -m pip install --upgrade scidb-fetch
scidb-fetch --help
```

In Colab, run `%pip install --upgrade scidb-fetch` in a code cell.
Zenodo support requires version 1.1.0 or newer.
To install from a local checkout or wheel, see [Install from another folder](#install-from-another-folder).

## Research dashboard preview

Search for papers that describe or use a dataset. The dashboard runs locally
and includes a prebuilt React interface. You can try it without an AI account,
an API key or a dataset download.

On macOS or Linux, open a terminal in the folder where you want to clone the project.
If you already have the repository, run `git fetch origin` and `git switch preview/ask-1.2.0.dev1` inside it, then start at the virtual environment step.

```sh
git clone --branch preview/ask-1.2.0.dev1 https://github.com/FatimaSaadat17/scidb-fetch.git
cd scidb-fetch
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[research]'
scidb-research
```

Open [the dashboard](http://127.0.0.1:8511). Keep the terminal open while using
it. Press Ctrl+C to stop. To return later, activate the same environment and
run `scidb-research` again.

1. Start with **View offline example**. In **Ask**, try “What errors were reported?”
2. Search for `CIFAR-10`, a dataset DOI or an accession number. You can also
   **Upload paper** and check the suggested dataset before searching.
3. Look below the search bar for the original paper and description when available.
   Open **Evidence and sources** to read the abstract. Bold names and identifiers
   show mentions. Green shading marks sentences suggesting dataset use. A mention
   alone does not establish reuse. Check the source and dataset version before citing a result.
4. Select **Save** on a paper. Open **Saved** beside **Guide** to export notes or
   Zotero RIS references. For direct imports, follow the [optional Zotero setup](research/README.md#optional-direct-import). Saved references and excerpts remain in this browser
   until you remove them.

**Preview limitations.** Public searches send search terms to scholarly indexes.
PDF parsing runs locally. Incomplete indexing and missing full text can hide
studies or limitations. A match is a lead to verify. **Ask** uses an installed Qwen model when
available and otherwise starts in excerpts-only mode. [Choose how Ask answers](research/README.md#choose-how-ask-answers)
to use ChatGPT, Claude or a different local model.

See the [research guide](research/README.md) for privacy, Zotero, model setup and
testing instructions. The [changelog](CHANGELOG.md) summarizes this preview.

## Try Zenodo

### Local download

Preview [record 2547339](https://zenodo.org/records/2547339) and download
only its PDF. The second command saves 374,525 bytes to
`./data/zenodo/2547339/FDMentor_FAIR_Data.pdf`.

```sh
scidb-fetch 10.5281/zenodo.2547339 --list
scidb-fetch zenodo:2547339 --file "FDMentor_FAIR_Data.pdf" --out ./data/zenodo/2547339
```

In Python, the same commands look like this.

```python
from scidb_fetch import fetch, list_files

record = "https://zenodo.org/records/2547339"
for item in list_files(record):
    print(item.name, item.size)
paths = fetch(record, files=["FDMentor_FAIR_Data.pdf"], out_dir="./data/zenodo/2547339", extract=False)
print(paths[0])
```

### Save to Google Drive

Open [Colab](https://colab.research.google.com/), choose **File → Upload notebook**
and select [examples/zenodo-drive.ipynb](examples/zenodo-drive.ipynb).
Run each cell in order. The first cell installs the package from PyPI.

If v1.1.0 or newer is already installed in Colab, run this cell directly.

```python
from scidb_fetch import fetch_to_drive

paths = fetch_to_drive(
    "10.5281/zenodo.2547339",
    files=["FDMentor_FAIR_Data.pdf"],
    folder="Research/Zenodo/2547339",
    extract=False,
)
print(paths[0])
```

Approve the Google Drive prompt. The file streams into **My Drive →
Research → Zenodo → 2547339**. The helper mounts Drive at `/content/drive`.
Use a folder relative to My Drive. For an existing custom mount, use
`fetch(..., out_dir="/your/mount/folder")`. Both functions accept
ScienceDB and Zenodo inputs. Use a separate folder per record and version
to avoid reusing files that share a name and size.

Zenodo accepts `10.5281/zenodo.2547339`, the corresponding DOI link,
a record URL or `zenodo:2547339`. For compatibility, bare IDs still select
ScienceDB. Zenodo may redirect an all-versions DOI to the latest record.
Use a version-specific DOI for reproducible results. Only public Zenodo
files are supported. ScienceDB credentials stay on ScienceDB hosts.

## Download on your Mac

### 1. Set up your terminal

**Already installed in `myvenv`?** Open Terminal in your test folder and run
the commands below. If you see the help menu, [skip to the file list](#2-preview-the-files).

```sh
source myvenv/bin/activate
scidb-fetch --help
```

**First time here?** Open Terminal in the folder where you want to work.
Run these commands to create a virtual environment and install the package. If you use Python 3.12, replace `python3.13` with
`python3.12`.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install scidb-fetch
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

### 1. Open a notebook

Open a [new Colab notebook](https://colab.research.google.com/#create=true)
with Python 3.12 or newer. Run each block in a separate cell with
**Shift+Enter**. Colab downloads directly to your mounted Drive.

### 2. Install the package in Colab

```python
%pip install --upgrade scidb-fetch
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

## Choose another ScienceDB dataset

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
python -m pip install "/path/to/dist/scidb_fetch-1.2.0.dev1-py3-none-any.whl"
```

## Development and packaging

Run these commands from the folder containing `pyproject.toml` with your
virtual environment active. The tests use mocked HTTP responses and RAR
extraction, so they won't download any datasets.

```sh
python -m pip install -e '.[test]'
python -m pytest -q tests
```

To include the optional research tests, run both suites from the same folder.

```sh
python -m pip install -e '.[research,test]'
python -m pytest -q tests research```

After editing React, [rebuild the interface](research/README.md#edit-the-interface) before packaging.
To build and check local distributions, run the following commands. The last line
prints the full path to the wheel.

```sh
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
ls "$PWD"/dist/*.whl
```

See [the PyPI description](PYPI.md) for the instructions that accompany a
published release.

## License

[MIT](LICENSE) © 2026 Fatima Ali.
