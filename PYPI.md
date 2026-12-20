# scidb-fetch

Download selected files from [Science Data Bank](https://www.scidb.cn/)
by DOI, dataset ID or detail URL. This independent Python package includes
a command-line tool, progress bars, resumable transfers and optional extraction.

## Install

Use Python 3.12 or newer.

```sh
python -m pip install scidb-fetch
```

In a Google Colab cell, use `%pip install scidb-fetch`.

## Try the CLI

List files without downloading their contents. Each row shows a relative
path, size in bytes and file ID.

```sh
scidb-fetch 10.57760/sciencedb.32459 --list
```

Download one archive from [RCLD](https://doi.org/10.57760/sciencedb.32459)
to the local `data` directory. Version V2 is about 546 MiB.

```sh
scidb-fetch 10.57760/sciencedb.32459 --file RCLD.rar --out ./data
```

Repeat `--file` for multiple paths. Omitting it downloads **all files**.
Use `--extract` to unpack and add `--cleanup` to delete an archive only
after successful extraction.

## Use Python

```python
from scidb_fetch import fetch, list_files

dataset = "https://www.scidb.cn/detail?dataSetId=15748f2b0c16481899953f71e2665ca1&version=V2"
for item in list_files(dataset):
    print(item.name, item.size)

paths = fetch(dataset, files=["RCLD.rar"], out_dir="./data", extract=False)
print(paths)
```

Python defaults to `extract=True` and `cleanup=False`. ZIP, TAR, TAR.GZ,
TGZ and RAR unpack into a sibling `<archive>.extracted` directory.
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
