# Changelog

## 1.2.0.dev0 · Unreleased

This work-in-progress version adds an optional [research dashboard](research/README.md).
The existing Python download API, `scidb-fetch` command and Colab workflows remain available.

- Replaced the Streamlit preview with a bundled React interface served on localhost.
- Added literature searches by dataset name and accession, alongside DOI searches.
  Researchers can inspect a local PDF and confirm suggested dataset identifiers.
- Added highlighted evidence of possible reuse, source excerpts and separate
  labels for study caveats with unclear dataset attribution.
- Added browser bookmarks, notes and RIS export across searches.
- Added optional retrieval from an existing RAGFlow index. Local passage search,
  Zotero, Unpaywall and Ollama remain available.

Search results depend on index coverage and accessible text. Review original
papers before relying on a match. Saved references and excerpts persist in the
current browser. See the [research guide](research/README.md) for data handling.

## 1.1.0

Added public Zenodo downloads alongside Science Data Bank, including support
for saving selected files to Google Drive in Colab.
