# Dataset literature preview

This local prototype runs from the repository root. It is separate from the
published downloader. It never downloads the dataset or modifies your library.

## Start

Use a Python 3.12+ virtual environment. Install the preview dependencies once.

```sh
python -m pip install '.[research]'
scidb-research
```

Open [the local app](http://127.0.0.1:8511). Stop the server with Ctrl+C.

## Try it

1. The offline view shows manually paraphrased notes from the [RCLD paper abstract](https://doi.org/10.16031/j.cghc.202601030).
   It is an example, not a live bibliography.
2. Select **Find papers** with the prefilled dataset DOI, or enter another
   dataset DOI, DOI link, Zenodo record link or `zenodo:ID`. For ScienceDB,
   use the dataset DOI. Add a distinctive dataset nickname if authors use
   it in experiments. Short acronyms can retrieve unrelated papers.
3. Inspect **How these papers were found**. Registry links, creator overlap,
   title similarity and citation direction carry different levels of evidence.
   Check each candidate against the linked publication.
4. **Original paper** lists candidate descriptions and specification passages.
   **Limitations** shows selected error or limitation passages. Counts from
   a validation subset should not be generalized to the whole dataset.
5. In **Reading list**, select the papers to keep and download a text file
   containing links, author names, evidence and search notes.
6. In **Ask the evidence**, try “What errors were reported?” or “What is the
   spatial resolution?” Leave the model blank for ranked passages. With an
   existing local Ollama model, enter its name (e.g. `qwen3.5:4b`) for query
   expansion and a draft answer with numbered sources. Check the references.
   The app checks that cited IDs exist, not that every generated claim follows.

## Discovery sources and open access

This extra is available from your **local checkout**. The published v1.1.0
does not include it. To run edits directly from the source tree, use
`python -m streamlit run research/app.py --server.address 127.0.0.1 --server.port 8511`.

1. Open **Discovery sources and open access**. Expanded search checks
   [OpenAIRE](https://graph.openaire.eu/docs/apis/scholexplorer/v3/use_case/)
   for links in both directions and asks [Semantic Scholar](https://api.semanticscholar.org/api-docs/recommendations)
   for related publications using up to two public paper DOIs. Recommendations
   are screened for topic overlap. Some queries return no new matches.
   An optional `S2_API_KEY` goes only to Semantic Scholar.
2. To locate open copies, enter your email in **Unpaywall contact email**
   before selecting **Find papers**. The dashboard sends it to
   [Unpaywall](https://data.unpaywall.org/products/api) alongside up to
   five public article DOIs. It is not added to exports. Leave the field
   blank to skip this step. Library-only mode skips public lookups.
3. Follow **Open access via Unpaywall** on a matching paper. If a PDF is
   available, save it and choose **Analyze a paper PDF locally**. Select
   the associated paper, upload its PDF and click **Check PDF for evidence**.
   The app checks for a title or DOI match, reads up to 40 pages of text
   and keeps page-labeled passages in session memory. Use trusted PDFs
   under 20 MB. Scans require OCR elsewhere. There is no automatic fetching
   from third-party file URLs.
4. In **Ask the evidence**, hybrid search combines BM25 with cosine
   similarity from a local Model2Vec model. It fuses both rankings and
   penalizes repetitive results. The first use downloads
   `minishlab/potion-base-8M` from Hugging Face. Embedding runs locally.
   Turn hybrid search off for lexical matching only. If the embedding
   model fails to load, the app falls back to BM25.

## Coverage and privacy

Live searches use DataCite and OpenAlex for dataset identifiers, OpenAlex for
DOI mentions and aliases, and Crossref and OpenAlex for titles and article
links. If neither registry supplies a title, the app checks the ScienceDB DOI
mirror and requires an exact metadata identifier match. Available full text
is requested from Europe PMC by PMCID.
OpenAlex can rate-limit anonymous queries. To use your own key, set
`OPENALEX_API_KEY` in the environment before launching the server.
Questions, vocabulary and retrieved passages go only to the configured
Ollama endpoint on 127.0.0.1:11434 when you supply a model name. Use a local
model. The app does not download Ollama models.

## How ranking works

- Paper discovery runs even if both dataset lookups return 404. A failed API
  call is recorded separately from a successful search with no hits.
- Article DOIs are normalized before merging. Candidates without DOIs use
  OpenAlex IDs. Duplicate records contribute metadata and retrieval signals.
- Title matching uses Jaccard similarity after removing generic terms. The
  overlap of five-word sequences in dataset and paper descriptions provides
  another signal alongside shared creators and registry links.
- The search follows incoming citations and up to 30 references for each of
  two description candidates. Shared authors and topic overlap help exclude
  unrelated methods papers from the bibliography.
- Explicit registry descriptions rank first. Evidence categories take priority
  over reciprocal rank fusion (sum of 1 / (60 + rank) across result lists).
  The UI shows up to 30 results. Up to four Europe PMC full texts supplement
  indexed abstracts. BM25 scores passages for questions with small boosts for
  requested evidence types. The thresholds are heuristics, not probabilities.
- English-language patterns look for an experiment and dataset identifier
  in the same sentence. Citations and backward references alone cannot confirm
  reuse. Missing full text, other languages and incomplete indexes can hide
  relevant work. An empty limitations section does not imply no limitations.

## Reproduce the checks

Run from the repository root. The second command calls live services.

```sh
python -m pytest -q tests research
python -m research.evaluate
```

The live check reports the rank of each known paper, mean reciprocal rank
for two description papers and top-five coverage of three known papers.
These are regression probes, not an estimate of overall precision or recall.
The evaluation labels are separate from the search code.

- [Road dataset](https://doi.org/10.12072/ncdc.dprsc.db6686.2024) —
  [description](https://doi.org/10.11922/11-6035.ncdc.2025.0043.zh) and
  [T-Net study](https://doi.org/10.3390/rs16193727). The
  [T-Net repository](https://github.com/Elijah0405/T-Net) explicitly links
  the dataset. The article predates the description, so this is a relevant
  prior study, not evidence of independent reuse of the published release.
- [RCLD](https://doi.org/10.57760/sciencedb.32459) —
  [description candidate](https://doi.org/10.16031/j.cghc.202601030).

## Zotero

Zotero is optional and off by default. Run this preview on your own computer
bound to 127.0.0.1. Never expose the app or Zotero API to the internet.

### Try the example without installing Zotero

1. Paste `10.12072/ncdc.dprsc.db6686.2024` into the DOI field and enter
   `T-Net` as the alternate name for this demonstration. This is a paper
   title keyword, not an official dataset name.
2. Open **Zotero · optional library search**, select **CSL JSON file**,
   turn on **Search saved papers only** and upload [example-library.json](example-library.json).
3. Choose **Find papers**. In **Reading list**, select the T-Net article.
   This metadata-only example shows a keyword match, not evidence of reuse.
4. Choose **Export selected references for Zotero (.ris)**. In Zotero use
   **File → Import** and choose the downloaded file. To look for accessible
   attachments, select the references, right-click and choose **Find Full Text**.
   An accessible PDF is not guaranteed.

### Search your own library

- **Desktop** — Open [Zotero](https://www.zotero.org/download/). Under
  **Settings → Advanced**, enable **Allow other applications on this computer
  to communicate with Zotero**. This lets other local apps read your library
  too. In the dashboard select **Zotero Desktop**. No API key is needed.
- **File** — In Zotero select the items you want, right-click **Export Items**,
  choose **CSL JSON**, then upload the exported file in **CSL JSON file** mode.
  The preview accepts up to 10 MB of citation metadata and abstracts.
- **Search saved papers only** skips public searches. Use the dataset DOI and
  a distinctive alternate name. Without a registry lookup the dataset title
  is unknown. Leave this switch off to merge library matches with public
  candidates by DOI or normalized publication title.
- **Read indexed PDF text** checks the first PDF on up to six Desktop items.
  The preview requests up to 300,000 characters per indexed attachment,
  removes trailing references where recognized, and extracts matching passages.
  Unindexed or scanned PDFs may have no accessible text. This does not fetch
  files from publishers. Desktop search covers the personal library, up to
  40 hits per search term and up to 30 additional attachment parents.

The preview reads library records without writing to Zotero. The reading
list marks saved papers and displays a Zotero selection URI for Desktop
items. Public searches receive the DOI and optional alias you typed,
never the contents of your library. Optional Ollama analysis may include
local excerpts. The RIS export contains bibliographic fields only. Review
the import for duplicates and missing metadata. Downloaded text notes can
include evidence excerpts, so check them before sharing.

[Zotero local API guide](https://www.zotero.org/support/dev/web_api/v3/local_api)
