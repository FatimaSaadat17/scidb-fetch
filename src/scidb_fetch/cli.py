"""Command line interface for scidb-fetch."""

import argparse
import os

import requests

from . import fetch, list_files


def main() -> None:
    parser = argparse.ArgumentParser(prog="scidb-fetch", description=__doc__)
    parser.add_argument(
        "dataset_id",
        nargs="?",
        help="ScienceDB or Zenodo DOI, record URL, ScienceDB dataSetId or zenodo:ID",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--list", action="store_true")
    group.add_argument("--file-id")
    group.add_argument("--download-url")
    parser.add_argument(
        "--file",
        action="append",
        help="Exact relative path (repeatable), or direct output filename",
    )
    parser.add_argument("--out", default="./data")
    parser.add_argument("--extract", action="store_true")
    parser.add_argument("--cleanup", action="store_true")
    args = parser.parse_args()
    token = os.getenv("SCIDB_TOKEN")
    if args.cleanup and not args.extract:
        parser.error("--cleanup requires --extract")
    try:
        if args.list:
            if not args.dataset_id:
                parser.error("--list requires a dataset")
            for item in list_files(args.dataset_id, token):
                print(item.name, item.size, item.file_id, sep="\t")
        else:
            for path in fetch(
                args.dataset_id,
                args.file,
                args.out,
                args.extract,
                args.cleanup,
                token,
                file_id=args.file_id,
                download_url=args.download_url,
            ):
                print(path)
    except (OSError, ValueError, RuntimeError, requests.RequestException) as exc:
        parser.error(str(exc))
