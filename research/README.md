# Find papers that use a dataset

**v1.2.0.dev1 · Work in progress.** The [standard downloader](../README.md#install) works independently. Install the preview from this checkout.

This local React dashboard searches the literature without downloading a dataset. It runs from this checkout and includes a prebuilt interface. You need Python 3.12 or newer. Node is only needed to edit the interface.

## Start on macOS

From the repository root, run the following commands once.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[research,test]'
scidb-research
```

Open [the dashboard](http://127.0.0.1:8511). Keep Terminal open while you use it. Press Ctrl+C to stop it. If the address is already in use, check whether the dashboard is already running. Next time, run `source .venv/bin/activate` and `scidb-research` from the same folder.

## First search

1. Choose **View offline example** to see paraphrased notes from the [RCLD abstract](https://doi.org/10.16031/j.cghc.202601030). Try **Ask** with “What errors were reported?”
2. For a live search, enter a dataset name such as `CIFAR-10`, an accession such as `GSE10072`, a DOI such as `10.12072/ncdc.dprsc.db6686.2024`, a DOI link or a Zenodo record link. Select **Find papers**. Use a DOI when possible to distinguish different releases. For other repository URLs, copy the DOI or dataset name. Add a distinctive alternate name in **Search options**.
3. Check **Search sources** for unavailable services. Available descriptions and original paper links appear below the search bar. Under **Possible reuse**, check the sentence and dataset version. A citation or topical match alone cannot establish use.
4. Read reported limitations and errors directly on **Possible reuse** cards. Check each quote in context. Study caveats with unclear dataset attribution are listed separately. Expand **Evidence and sources** for specifications, matching reasons and abstracts. You can attach the corresponding paper's PDF here to add evidence. The dashboard checks its opening pages for the title or DOI.
5. Bookmark relevant papers and open **Saved** beside **Guide** to download notes or export a Zotero RIS file. Saved citations and evidence excerpts stay in this browser across searches and restarts until removed. Use the trash icon to remove one. Avoid saving private excerpts on shared computers. The local server holds up to 12 reviews in memory. Access expires after one hour. Stop the server to clear memory.

## Start from a paper

Select **Upload paper** and choose a trusted, text-based PDF under 20 MB. The local parser checks up to 40 pages, stops at recognized reference headings and suggests dataset names, accessions and DOIs. Scans need OCR first. Suggestions can include models and paper titles. Read the page excerpt and correct the dataset in the search field, or enter one manually.

Check the optional **Paper DOI** separately. With this field filled, the dashboard excludes records with that DOI and can request Semantic Scholar recommendations even when expanded search is off. Clear the field to skip this seed. Choose **Find papers** to send the confirmed search terms and optional paper DOI to public services. The PDF stays local.

## Choose how Ask answers

Dataset search checks scholarly indexes and available text without sending your query to GPT or Qwen. In the dataset search bar or **Ask**, click the current model name to choose how to answer questions about retrieved evidence. Your choice applies in both places. If you are signed in with ChatGPT, choose **Disconnect** before switching.

| Mode | When to use it |
| --- | --- |
| Qwen · no sign-in | The default when a supported Qwen model is installed on the backend. No API credits needed. |
| ChatGPT · sign in | Use your eligible ChatGPT plan. Only ChatGPT generates answers while connected. |
| Claude Sonnet 4.6 · API key | Use an Anthropic API key for one question. Separate API charges apply. |
| GPT-4.1 mini · OpenAI API | Use an OpenAI API key for one question. Separate API charges apply. |
| Ollama | Pick a different installed model for local analysis. |
| Source excerpts | Read the passages directly. This is the default when Qwen is unavailable. |

Select a citation number in an answer to jump to the source passage. Check the
paper and dataset version before relying on the draft. If a provider fails,
Ask shows the available evidence without retrying through a different provider.

### Qwen on the backend

The Python server checks [Ollama's model list](https://docs.ollama.com/api/tags)
on port 11434. It prefers `qwen3.5:4b` and recognizes several other small Qwen
models. If Qwen is missing, select **Set up local AI with Qwen** under the search bar or choose **Set up Qwen** in the model picker. Install and open [Ollama](https://ollama.com/download) if prompted and choose **Check again**. Select **Download Qwen** to start the [Ollama download](https://docs.ollama.com/api/pull). Allow about 4 GB for the model. Progress is shown per layer. When installation is verified, choose **Use Qwen in Ask**. Select **Source excerpts** to work without a download.

For semantic passage matching, open **Search options** and enable **Semantic passage search for Ask**. This uses a separate embedding model downloaded on first use. To pick a particular installed Qwen model, set
`SCIDB_QWEN_MODEL` before launch. An empty value disables automatic selection.

```sh
SCIDB_QWEN_MODEL=qwen3.5:4b scidb-research
```

With this local preview, the backend is your computer. Keep the server on
loopback. A future hosted deployment would process Qwen questions and evidence
on the host machine and require separate access controls and capacity planning.
Leave RAGFlow off for local-only questions. Public literature searches still use
external indexes.

### Try Ask with Claude

Choose **Claude Sonnet 4.6 · API key**, ask a question, then enter an Anthropic
API key and choose **Send once**. The [Claude Messages API](https://platform.claude.com/docs/en/api/messages/create)
receives the question, titles and up to six retrieved excerpts. Only send text
you have permission to share. The app does not keep a key for the next question.

## Try Ask with ChatGPT

After updating an older checkout, activate the project environment and rerun
`python -m pip install -e '.[research]'` before starting `scidb-research`.
Use [127.0.0.1:8511](http://127.0.0.1:8511) on your own computer. Keep the
server on loopback. Use the supplied launcher, which omits request URLs from
access logs. Do not proxy the dashboard or run it in debug mode.

1. Choose **View offline example** and open **Ask**. The example uses public
   notes, so you can test the connection without uploading a paper.
2. Open the model picker, select **ChatGPT**, then **Sign in with ChatGPT**. Sign in only
   on OpenAI's site, check the app name and grant plan access if you agree.
   Return to the dashboard tab. Allow pop-ups for the local dashboard if needed.
3. When **Connected** appears, select a model and ask “What limitations
   or errors were reported?” Confirm the sharing prompt. Check the draft's
   citation numbers against the displayed excerpts. If no supporting passages
   are found, no question goes to OpenAI.
4. Open the model picker and choose **Disconnect** when finished. Check [ChatGPT usage and app access](https://chatgpt.com/settings/usage)
   if you close the server abruptly or remote revocation cannot be confirmed.

[Sign in with ChatGPT](https://developers.openai.com/siwc/quickstart) requires
an eligible plan and available usage. Alternatively, choose **GPT-4.1 mini · OpenAI API**. Ask a question, enter your
own key and choose **Send once**. This uses GPT-4.1 mini and separate API billing.
The dashboard requires a fresh entry for each question. Decline browser offers to remember the key. Never put a
key in chat, a support ticket, the repository or a screenshot.

### Connection privacy

- The app never asks for your ChatGPT password. OpenAI handles sign-in.
  The local server validates the identity token and discards the profile.
  A manually entered OpenAI or Anthropic API key is used only during the current request.
  The input is cleared when you submit it. The server keeps no API key session.
  ChatGPT sign-in uses temporary OAuth tokens held in server memory for up to 30 minutes.
  The tab keeps a temporary session handle in memory. Refreshing loses access.
  A short-lived HTTP-only cookie helps verify the sign-in callback.
- A random installation ID at `~/.config/scidb-fetch/host-id` identifies this
  installation to OpenAI. No account name, email, key or token is written there.
  Account registrations are not remembered by the dashboard, so you may be
  prompted to authorize again. OpenAI controls its own cookies and app records.
- Each confirmed cloud question sends the question and up to six passages,
  including their paper titles and evidence labels. This can include excerpts
  from local PDFs. OpenAI requests use
  `store: false`. [Provider data policies](https://developers.openai.com/api/docs/guides/your-data)
  may still apply. Do not share material you lack permission to send.
- To keep questions local, use Qwen or source excerpts and leave RAGFlow off. Ollama
  runs locally when configured. **Saved** stores your chosen paper references
  and evidence excerpts separately from sign-in. Disconnecting leaves them intact.

## Search options

Use the sliders in the search box beside **Upload paper**. Adjust the fields and select **Find papers**. The dot on the sliders indicates custom options. **Reset** restores deep search and clears the alternate name.

| Setting | When to use it |
| --- | --- |
| Alternate dataset name | Enter a nickname such as RCLD if authors use it instead of the DOI. |
| Deep search | Look for additional links, recommendations and up to 12 accessible full texts. Choose **Quick** to check up to four full texts. |

Try “What limitations did the cited papers report?” in **Ask**. This checks
available text from cited and citing papers as well as possible reuse studies.
**Dataset use unverified** means the excerpt may describe a limitation of that
study alone. A title or reference without accessible text cannot support an answer.
Attach the article under **Evidence and sources** to include its text.

## Optional services

- **Settings → Integrations → Unpaywall email** sends the address only to [Unpaywall](https://data.unpaywall.org/products/api) with up to five public paper DOIs. Leave blank to skip. Refreshing clears the address. Exports omit it.
- Expanded discovery checks OpenAIRE links for DOIs and screens Semantic Scholar recommendations when a paper DOI is available. Optional `OPENALEX_API_KEY` and `S2_API_KEY` environment variables supply the respective API keys.
- **Ask** ranks passages from original paper candidates and possible reuse studies, plus related studies for questions about limitations. Local semantic search combines BM25 with Model2Vec and falls back to keywords on failure. First use downloads `minishlab/potion-base-8M`. Choose an answer mode as described above. Check citations yourself. A valid citation number does not guarantee a supported claim.

### InfiniFlow RAGFlow

If you already have a [RAGFlow index](https://ragflow.io/docs/http_api_reference), configure its server root, API key and knowledge base IDs in the same Terminal before starting the dashboard. The IDs below refer to RAGFlow collections, not research DOIs. Replace the example values. The hidden prompt keeps the key out of shell history in zsh.

```zsh
export RAGFLOW_BASE_URL='http://127.0.0.1:9380'
export RAGFLOW_DATASET_IDS='collection-id-1,collection-id-2'
read -rs 'RAGFLOW_API_KEY?RAGFlow API key: '
export RAGFLOW_API_KEY
scidb-research
```

Enable RAGFlow in **Settings** and use **Ask**. Only Qwen, Ollama and excerpts-only mode use RAGFlow. In those modes each question sends the dataset label, DOI, alternate name and question to the configured retrieval endpoint. Use a trusted server. Matching excerpts appear separately as unverified sources. The connector reads an existing index and never uploads PDFs, modifies collections or counts a retrieved chunk as a published study.

## Coverage

Name searches screen titles and abstracts across OpenAlex and Crossref. Selected accession patterns also search Europe PMC, including available full text. DOI searches check DataCite, OpenAlex and a ScienceDB fallback when needed. Short names can collide, papers can omit identifiers, and indexes can be incomplete. Verify any conclusions against the linked paper.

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
  The UI shows up to 30 results. Expanded discovery looks up missing Europe PMC IDs for up to 24 public article DOIs. Up to 12 Europe PMC full texts (four with expanded discovery off) supplement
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

**Without signing in**, save a paper and choose **Saved → Export RIS for Zotero**. In Zotero choose **File → Import** and select `reading-list.ris`. To test with fictional references, import [mock-library.json](mock-library.json) directly into Zotero as CSL JSON. Expect three entries with titles starting with `[TEST]`.

### Optional direct import

1. Register a [Zotero OAuth application](https://www.zotero.org/oauth/apps) for your local installation. Use the exact callback `http://127.0.0.1:8511/zotero/callback`. Keep the client credentials private. Never put them in the React app, a distributed installer or version control.
2. Stop the existing preview. From the checkout in your activated Python environment, use these commands in macOS **zsh**. Enter the app credentials at the hidden prompts. These are developer credentials, separate from your personal Zotero password.

   ```zsh
   python -m pip install -e '.[research]'
   (
     read -rs 'ZOTERO_CLIENT_KEY?Zotero client key: ' && echo
     read -rs 'ZOTERO_CLIENT_SECRET?Zotero client secret: ' && echo
     export ZOTERO_CLIENT_KEY ZOTERO_CLIENT_SECRET
     scidb-research
   )
   ```

3. Open [the local dashboard](http://127.0.0.1:8511) and choose **Settings → Integrations → Sign in with Zotero**. Review the permissions on Zotero’s site. The app requests personal library access and write permission, with notes and groups excluded.
4. Choose **Add to Zotero** on a paper or **Saved → Add all saved to Zotero**. Confirm to send citation metadata. The dashboard does not upload PDFs, evidence or notes. Imports go to your personal library. It skips citations already added in this connection without reading existing library items. Earlier imports may be duplicated. If a response is interrupted, check Zotero before retrying.
5. **Disconnect Zotero** clears local access. The server keeps the user key in memory for up to 30 minutes. The authorization on Zotero can remain valid after disconnect. Revoke it under [Zotero API keys](https://www.zotero.org/settings/keys). See [Zotero OAuth](https://www.zotero.org/support/dev/web_api/v3/oauth) and [write requests](https://www.zotero.org/support/dev/web_api/v3/write_requests).

## Edit the interface

Use Node 22.12+ to rebuild the bundled assets after editing React or CSS. From the repository root run the following and reload the dashboard.

```sh
cd research/web
npm ci
npm run build
```
