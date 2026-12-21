# scidb-fetch

Download selected files from [Science Data Bank](https://www.scidb.cn/)
by DOI, dataset ID or detail URL. This independent Python package includes
a command-line tool, progress bars, resumable transfers and optional extraction.

## Install v1.0.0 from GitHub

Run this command in a Python 3.12+ environment.

```sh
python -m pip install "https://github.com/FatimaSaadat17/scidb-fetch/releases/download/v1.0.0/scidb_fetch-1.0.0-py3-none-any.whl"
```

In Google Colab, run the following in a code cell.

```python
%pip install "https://github.com/FatimaSaadat17/scidb-fetch/releases/download/v1.0.0/scidb_fetch-1.0.0-py3-none-any.whl"
```

## Download from the terminal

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
- The default is the highest numbered version. To pin a version, use
  a detail URL as in the Python example.
- DOI resolution requires a registered ScienceDB URL with a `dataSetId`.
  If resolution fails, use that ID directly. Restricted datasets may
  require permission from the provider.
