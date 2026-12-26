# scidb-fetch

Download selected files from [Science Data Bank](https://www.scidb.cn/) and public [Zenodo](https://zenodo.org/) records
by DOI, dataset ID or detail URL. This independent Python package includes
a command-line tool, progress bars, resumable transfers and optional extraction.

## Install

Use Python 3.12 or newer.

```sh
python -m pip install scidb-fetch
```

## Optional research dashboard · work in progress

The v1.2 development preview includes a local React dashboard for exploring
dataset descriptions, possible reuse and reported limitations. It accepts
dataset names, DOIs, accessions and text-based papers. Verify results against
the original publications.

To test this unreleased feature, follow the [checkout instructions](https://github.com/FatimaSaadat17/scidb-fetch/blob/preview/ask-1.2.0.dev1/research/README.md).
The dashboard uses the optional `research` dependencies and a separate
`scidb-research` command. The downloader works independently.

## Zenodo on your computer or Google Drive

Use a Zenodo DOI, record URL or an ID prefixed with `zenodo:`.

```sh
scidb-fetch zenodo:2547339 --list
scidb-fetch 10.5281/zenodo.2547339 --file FDMentor_FAIR_Data.pdf --out ./data/zenodo/2547339
```

In Google Colab, run `%pip install scidb-fetch` in a cell first.
Approve the mount prompt to save the file under **My Drive → Zenodo → 2547339**.

```python
from scidb_fetch import fetch_to_drive

paths = fetch_to_drive("zenodo:2547339", files=["FDMentor_FAIR_Data.pdf"],
                       folder="Zenodo/2547339", extract=False)
print(paths[0])
```

## ScienceDB from the terminal

First, preview the dataset. This command shows each file’s path, size in
bytes and ID without downloading the files.

```sh
scidb-fetch 10.57760/sciencedb.32459 --list
```

If the listing includes `RCLD.rar`, run the next command to save it in
a folder called `data` inside your current directory. The [RCLD V2
archive](https://doi.org/10.57760/sciencedb.32459) is about 546 MiB.

```sh
scidb-fetch 10.57760/sciencedb.32459 --file RCLD.rar --out ./data
```

Repeat `--file` for multiple paths. Omitting it downloads **all files**.
Use `--extract` to unpack and add `--cleanup` to delete an archive only
after successful extraction.

## Download from Python

```python
from scidb_fetch import fetch, list_files

dataset = "https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2"
for item in list_files(dataset):
    print(item.name, item.size)

paths = fetch(dataset, files=["RCLD.rar"], out_dir="./data", extract=False)
print(paths)
```

The example uses `extract=False` to keep the download as an archive.
By default, Python extracts the files and keeps the original archive.
ZIP, TAR, TAR.GZ, TGZ and RAR files unpack into a folder named
`<archive>.extracted` beside the archive.
RAR extraction requires the external `unrar` executable. In Colab run
`!apt-get install -y unrar`. Only extract trusted archives.

## Recovery and access

- Repeat the same command to resume a partial download. A server that
  ignores HTTP Range requests causes a restart. Existing files of the
  listed size are reused without checksum verification. Use a separate
  directory for each dataset version.
- ScienceDB selects the highest numbered version. To pin a version, use
  a detail URL as in the Python example.
- ScienceDB DOI resolution requires a registered ScienceDB URL with a `dataSetId`.
  If resolution fails, use that ID directly. Restricted datasets may
  require permission from the provider.
