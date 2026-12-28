# scidb-fetch desktop preview for macOS

Open `desktop/dist/scidb-fetch-darwin-arm64/scidb-fetch.app` in Finder on the Apple Silicon Mac used to build it. The app includes Electron, the dashboard and its Python runtime. Build output is ignored by Git. This is an ad-hoc signed local test build without Apple notarization.

## Try it

1. Quit the web preview first if it is running. Both use port 8511 to receive sign-in callbacks.
2. Open the app and choose **View offline example**. Expand **Evidence and sources**. Open **Ask** and try “What errors were reported?” Choose **Source excerpts** for a test without a model.
3. Save a paper, open **Saved**, and try **Export RIS for Zotero**. The desktop app keeps bookmarks separately from the browser. Quit with Command-Q and reopen to check that the bookmark remains.
4. For a live search, enter `CIFAR-10` and choose **Find papers**. Public searches need internet access.

The app starts its own loopback backend and stops it on quit. Closing the last window quits the app. Use the desktop window for searches. Ordinary browser requests to the desktop backend are blocked. External HTTPS links and provider sign-ins open in the default browser. After authorizing, return to the app. Use the **Ask** picker beside **Find papers** to select an answer model. Local models require Ollama. If Qwen is missing, choose **Set up Qwen** and follow the [download steps](../research/README.md#qwen-on-the-backend).

For optional Zotero direct imports, see [Zotero setup](../research/README.md#optional-direct-import). Finder launches do not inherit shell exports. To use local credentials, follow the zsh instructions there and replace the `scidb-research` line with the following command from the repository root, after quitting any running instance.

```sh
env -u ELECTRON_RUN_AS_NODE ./desktop/dist/scidb-fetch-darwin-arm64/scidb-fetch.app/Contents/MacOS/scidb-fetch
```

## Build locally

Use Python 3.12, Node 22.12 or newer, npm and macOS command line tools. Run from the repository root.

```sh
python3.12 -m venv desktop/.venv
desktop/.venv/bin/python -m pip install -r research/requirements.txt 'pyinstaller>=6.12,<7' pytest
cd desktop
npm ci
npm run smoke
npm run package
```

Use `npm start` in this directory to run from source. After editing React, rebuild the [web assets](../research/README.md#edit-the-interface) before packaging. The packaging script writes the native architecture app and ZIP under `desktop/dist`. The ZIP is created after strict signature verification in a temporary folder. Finder metadata added by cloud-synced folders can affect strict verification of an unpacked copy.

Run the backend tests from the repository root with `desktop/.venv/bin/python -m pytest -q tests research desktop/test_backend.py`. To test the packaged app without touching saved data, run the executable shown above with `--smoke-test`. This uses a temporary profile and a temporary loopback port.
