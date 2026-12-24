import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  SlidersHorizontal,
  Sparkles,
  BookOpen,
  Search,
  Database,
  FileUp,
  ArrowRight,
  ArrowUpRight,
  X,
  LoaderCircle,
  Bookmark,
  Mountain,
  Images,
  Route,
} from "lucide-react";
import { Butterfly, Border, Flight } from "./Art";
import "@fontsource/instrument-serif/latin-400.css";
import "@fontsource/instrument-serif/latin-400-italic.css";
import "./style.css";
import { ReadingList, useReadingList } from "./ReadingList";

async function api(path, fields) {
  const body = new FormData();
  for (const [key, val] of Object.entries(fields || {}))
    if (val || val === 0) body.append(key, val);
  const res = await fetch("/api/" + path, {
    method: fields ? "POST" : "GET",
    headers: { "X-Research": "1" },
    body: fields ? body : null,
  });
  if (!res.headers.get("content-type")?.includes("json")) {
    if (res.ok) return res.blob();
    throw Error("Request failed. Check the local server and retry.");
  }
  const data = await res.json();
  if (!res.ok) throw Error(data.error);
  return data;
}
const examples = [
  [Images, "CIFAR-10", "Image classification", "CIFAR-10"],
  [
    Route,
    "Road surface conditions",
    "Computer vision",
    "10.12072/ncdc.dprsc.db6686.2024",
  ],
  [Mountain, "RCLD", "Remote sensing", "10.57760/sciencedb.32459"],
];
function Dialog({ title, close, children }) {
  const ref = useRef();
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-label={title}>
      <div className="row">
        <h2>{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function Settings({ opt, set, enabled }) {
  function field(key, title, type = "text") {
    return (
      <label>
        <input
          type={type}
          {...(type === "checkbox"
            ? { checked: !!opt[key] }
            : { value: opt[key] || "" })}
          onChange={(e) =>
            set({
              ...opt,
              [key]: type === "checkbox" ? e.target.checked : e.target.value,
            })
          }
        />
        {title}
      </label>
    );
  }
  return (
    <div className="settings">
      <p className="kicker">Paper discovery</p>
      {field("alias", "Alternate dataset name")}
      {field("email", "Unpaywall contact email (optional)", "email")}
      <small>
        Only Unpaywall receives this email when looking for open copies.
      </small>
      {field(
        "expanded",
        "Expanded discovery and deeper full-text checks",
        "checkbox",
      )}
      <p className="kicker">Zotero</p>
      <select
        aria-label="Library"
        value={opt.library || ""}
        onChange={(e) =>
          set({
            ...opt,
            library: e.target.value,
            private: false,
            csl: null,
            pdfs: false,
          })
        }
      >
        <option value="">Off</option>
        <option value="desktop">Zotero Desktop</option>
        <option value="file">CSL JSON file</option>
      </select>
      {opt.library === "file" && (
        <>
          <input
            aria-label="CSL JSON file"
            type="file"
            accept=".json"
            onChange={(e) => set({ ...opt, csl: e.target.files[0] })}
          />
          {opt.csl?.name}
        </>
      )}
      {opt.library && field("private", "Search Zotero only", "checkbox")}
      {opt.library === "desktop" &&
        field("pdfs", "Read indexed PDF text", "checkbox")}
      <p className="kicker">Ask the evidence</p>
      {field(
        "hybrid",
        "Local semantic search (downloads model on first use)",
        "checkbox",
      )}
      {field("model", "Local Ollama model (optional)")}
      {enabled ? (
        field(
          "ragflow",
          "Also send dataset and question to RAGFlow",
          "checkbox",
        )
      ) : (
        <small>
          Set RAGFlow credentials on the server to search a private index.
        </small>
      )}
    </div>
  );
}
// Highlight only the sentence selected by the evidence extractor.
function Evidence({ text, use }) {
  const sentence = use?.split(" · ").slice(1).join(" · ");
  if (!sentence || !text) return text;
  const normalized = text.replace(/\s+/g, " ");
  const start = normalized.indexOf(sentence);
  if (start < 0) return text;
  return (
    <>
      {normalized.slice(0, start)}
      <strong className="usage">{sentence}</strong>
      {normalized.slice(start + sentence.length)}
    </>
  );
}

function DatasetDescription({ result }) {
  const originals = result.papers.filter((p) => p.original);
  const first = originals[0];
  const description =
    result.description ||
    first?.evidence.Specifications?.[0] ||
    first?.abstract;
  const [expanded, setExpanded] = useState(false);
  return (
    <div className="dataset-summary">
      {description && (
        <p>
          {expanded || description.length <= 320
            ? description
            : description.slice(0, 320) + "…"}{" "}
          {description.length > 320 && (
            <button className="inline" onClick={() => setExpanded(!expanded)}>
              {expanded ? "Show less" : "Read more"}
            </button>
          )}
        </p>
      )}
      {originals.map((p, i) => (
        <div key={i}>
          <strong>{p.original}</strong> ·{" "}
          <a href={p.url || undefined} target="_blank" rel="noreferrer">
            {p.title} {p.url && <ArrowUpRight />}
          </a>
        </div>
      ))}
      {!originals.length && (
        <small>
          No original paper identified.{" "}
          {result.doi
            ? "Check the search sources below."
            : "Try the dataset DOI to check registry links."}
        </small>
      )}
    </div>
  );
}

const limits = "Reported limits and errors";
const study = "Study limitations · dataset attribution unclear";
function limitationPriority(paper) {
  if (paper.evidence[limits]?.length) return 2;
  if (paper.evidence[study]?.length) return 1;
  return 0;
}
function Limitations({ paper }) {
  const direct = paper.evidence[limits] || [];
  const caveats = paper.evidence[study] || [];
  return (
    <section className="limitations">
      <strong>Reported limitations and errors</strong>
      {direct.length ? (
        <ul>
          {direct.map((t) => (
            <li key={t}>
              <Evidence text={t} use={paper.use} />
            </li>
          ))}
        </ul>
      ) : (
        <small>
          No dataset-specific limitation found in the text checked.{" "}
          {paper.source.includes("PDF") || paper.source.includes("full text")
            ? "Check the discussion in the paper."
            : "Attach the paper’s PDF under Evidence and sources for a deeper check."}
        </small>
      )}
      {caveats.length > 0 && (
        <>
          <strong>Study caveats · link to this dataset unclear</strong>
          <ul>
            {caveats.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function App() {
  const [opt, set] = useState({ expanded: true }),
    [enabled, enable] = useState(false),
    [modal, show] = useState(""),
    [upload, mode] = useState(false),
    [query, type] = useState(""),
    [paper, identify] = useState(null),
    [seed, edit] = useState(""),
    [busy, wait] = useState(""),
    [error, fail] = useState(""),
    [result, display] = useState(null),
    list = useReadingList(),
    [tab, view] = useState("All papers"),
    [question, setQuestion] = useState(""),
    [answers, answer] = useState(null);
  const panel = useRef();
  useEffect(() => {
    api("options")
      .then((data) => enable(data.ragflow))
      .catch(() => fail("Could not connect to the local server."));
  }, []);
  async function run(label, fn) {
    if (busy) return;
    wait(label);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail(e.message);
    } finally {
      wait("");
    }
  }
  function reset() {
    display(null);
    setQuestion("");
    answer(null);

    view("All papers");
    fail("");
  }
  function find(q, sample = false, source = upload ? seed : "") {
    reset();
    run("Checking papers and citations…", async () => {
      if (!sample && opt.library === "file" && !opt.csl)
        throw Error("Choose a CSL JSON file in Settings.");
      const data = await api(
        "search",
        sample
          ? { sample: true }
          : { ...opt, query: q, seed: source, model: "" },
      );
      display({ ...data, sample });
      requestAnimationFrame(() =>
        panel.current?.scrollIntoView({ block: "start" }),
      );
    });
  }
  function read(pdf) {
    if (!pdf) return;
    reset();
    identify(null);
    edit("");
    type("");
    run("Reading PDF locally…", async () => {
      const data = await api("identify", { pdf });
      identify({ ...data, name: pdf.name });
      edit(data.paper);
      type(data.choices[0]?.name || "");
    });
  }
  function ask(questionText) {
    const question = questionText.trim();
    if (!question || busy) return;
    setQuestion(question);
    answer(null);
    run("Ranking passages…", async () =>
      answer(
        await api("ask", {
          question,
          id: result.id,
          model: opt.model,
          hybrid: opt.hybrid,
          ragflow: opt.ragflow,
        }),
      ),
    );
  }
  const papers = result?.papers || [];
  const counts = {
    "All papers": papers.length,

    "Possible reuse": papers.filter((p) => p.use).length,
  };
  const searchable = papers.filter((p) => p.searchable);
  const prompts = [];
  if (counts["Possible reuse"])
    prompts.push("Which studies used this dataset?");
  if (searchable.some((p) => p.evidence.Specifications?.length))
    prompts.push("What are the dataset specifications?");
  if (
    searchable.some(
      (p) => p.evidence[limits]?.length || p.evidence[study]?.length,
    )
  )
    prompts.push("What limitations or errors were reported?");
  const noText = !searchable.length && !opt.ragflow;
  const back = (
    <button className="back" onClick={() => view("All papers")}>
      View all papers <ArrowRight />
    </button>
  );
  const addText = papers.length
    ? "Open Evidence and sources on a relevant paper and attach its PDF, or search again with an alternate dataset name in Settings."
    : "Try another name or DOI.";
  const selected = paper?.choices.find((c) => c.name === query);
  const attached = upload && paper;
  const rows =
    result?.papers
      .map((p, i) => ({ ...p, i }))
      .filter(
        (p) => tab === "All papers" || (tab === "Possible reuse" && p.use),
      ) || [];
  if (tab === "Possible reuse")
    rows.sort((a, b) => limitationPriority(b) - limitationPriority(a));
  return (
    <>
      <header>
        <nav>
          <a href="/" className="brand">
            <Butterfly />
            scidb-fetch
          </a>
          <button
            aria-label={"Saved (" + list.saved.length + ")"}
            onClick={() => show("Saved")}
          >
            <Bookmark fill={list.saved.length ? "currentColor" : "none"} />{" "}
            <span>Saved</span>
            {list.saved.length > 0 && <small>{list.saved.length}</small>}
          </button>
          <button aria-label="Guide" onClick={() => show("Guide")}>
            <BookOpen /> <span>Guide</span>
          </button>
          <button
            aria-label="Settings"
            className="pill"
            onClick={() => show("Settings")}
          >
            <SlidersHorizontal /> <span>Settings</span>
          </button>
        </nav>
      </header>
      <main>
        <section className={"hero " + (result ? "compact" : "")}>
          <Border />
          <Border right />
          <div className="center">
            {!result && (
              <>
                <Flight />
                <h1>
                  Find papers that use
                  <br />
                  <em>your dataset.</em>
                </h1>
                <p className="intro">
                  Trace a dataset back to its original paper and explore how
                  others used it.
                </p>
              </>
            )}
            <form
              className="search"
              onSubmit={(e) => {
                e.preventDefault();
                find(query);
              }}
            >
              <div className="tabs">
                {["Dataset", "Upload paper"].map((name, i) => (
                  <button
                    key={name}
                    type="button"
                    disabled={!!busy}
                    aria-pressed={upload === !!i}
                    onClick={() => {
                      if (upload !== !!i) {
                        mode(!!i);
                        type("");
                        edit("");
                        identify(null);
                        reset();
                      }
                    }}
                  >
                    {i ? <FileUp /> : <Database />}
                    {name}
                  </button>
                ))}
              </div>
              {upload && !paper ? (
                <label
                  className="drop"
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    read(e.dataTransfer.files[0]);
                  }}
                >
                  <FileUp /> Choose or drop a PDF{" "}
                  <small>Read locally · Up to 20 MB · First 40 pages</small>
                  <input
                    type="file"
                    accept=".pdf"
                    disabled={!!busy}
                    onChange={(e) => read(e.target.files[0])}
                  />
                </label>
              ) : (
                <>
                  {attached && (
                    <div className="confirm">
                      <div className="row">
                        <strong>{paper.name}</strong>
                        <button
                          type="button"
                          onClick={() => {
                            reset();
                            identify(null);
                            edit("");
                            type("");
                          }}
                        >
                          Change PDF
                        </button>
                      </div>
                      {paper.choices.length ? (
                        <>
                          <p>Confirm the dataset or edit the search below.</p>
                          <select
                            aria-label="Dataset suggestions"
                            value={selected?.name || ""}
                            onChange={(e) => type(e.target.value)}
                          >
                            <option value="">Enter manually</option>
                            {paper.choices.map((c) => (
                              <option key={c.name}>{c.name}</option>
                            ))}
                          </select>
                          {selected && (
                            <blockquote>
                              {selected.page} · …{selected.context}…
                            </blockquote>
                          )}
                        </>
                      ) : (
                        <p>
                          No clear dataset found. Enter its name or DOI below.
                        </p>
                      )}
                      <label>
                        Paper DOI for recommendations (optional)
                        <input
                          value={seed}
                          onChange={(e) => edit(e.target.value)}
                        />
                      </label>
                      <small>
                        {opt.private
                          ? "Searching your library only."
                          : "Only the confirmed search terms and optional paper DOI go to public indexes. Clear the DOI to skip recommendations."}
                      </small>
                    </div>
                  )}
                  <div className="bar">
                    <Search />
                    <input
                      required
                      disabled={!!busy}
                      aria-label="Dataset"
                      placeholder="Dataset name, DOI or accession"
                      maxLength={200}
                      value={query}
                      onChange={(e) => type(e.target.value)}
                    />
                    <button className="primary" disabled={!!busy}>
                      Find papers <ArrowRight />
                    </button>
                  </div>
                </>
              )}
            </form>
            {opt.private && <small>Zotero only</small>}
            {busy && !result && (
              <p role="status">
                <LoaderCircle className="spin" />
                {busy}
              </p>
            )}
            {!result && error && <p role="alert">{error}</p>}
          </div>
        </section>
        {!result ? (
          <section className="content examples">
            <div className="row">
              <h2>Try a dataset</h2>
              <button disabled={!!busy} onClick={() => find("", true)}>
                View offline example <ArrowUpRight />
              </button>
            </div>
            <div className="cards">
              {examples.map(([Icon, title, topic, q]) => (
                <button
                  disabled={!!busy}
                  key={q}
                  onClick={() => {
                    mode(false);
                    identify(null);
                    edit("");
                    type(q);
                    find(q, false, "");
                  }}
                >
                  <span className="icon">
                    <Icon />
                  </span>
                  <span>
                    {title}
                    <small>{topic}</small>
                  </span>
                  <ArrowUpRight />
                </button>
              ))}
            </div>
          </section>
        ) : (
          <section className="content results" ref={panel}>
            <p className="kicker">
              {result.sample
                ? "Offline example · paraphrased notes"
                : result.doi || "Dataset search"}
            </p>
            <h2>{result.title}</h2>
            <DatasetDescription key={result.id} result={result} />
            {list.error && <p role="alert">{list.error}</p>}
            <details>
              <summary>
                Search sources{" "}
                {result.warnings.length > 0 && "· Some lookups failed"}
              </summary>
              {[...new Set([...result.warnings, ...result.trace])].map((t) => (
                <p key={t}>{t}</p>
              ))}
            </details>
            <div className="tabs">
              {["All papers", "Possible reuse", "Ask"].map((t) => (
                <button
                  key={t}
                  aria-pressed={t === tab}
                  onClick={() => view(t)}
                >
                  {t === "Ask" && (
                    <Sparkles aria-hidden="true" className="sparkles" />
                  )}
                  {t}
                  {t in counts ? " (" + counts[t] + ")" : ""}
                </button>
              ))}
            </div>
            {busy && (
              <p role="status">
                <LoaderCircle className="spin" />
                {busy}
              </p>
            )}
            {error && <p role="alert">{error}</p>}
            {tab === "Ask" ? (
              <>
                <p>
                  {searchable.length
                    ? `Ask searches passages from ${searchable.length} paper${searchable.length === 1 ? "" : "s"} with description or experimental evidence. `
                    : "No searchable description or experimental passages yet. "}
                  {opt.model
                    ? "Ollama can draft a cited answer."
                    : "Results show source excerpts. For a written answer, set a local Ollama model in Settings."}
                </p>
                {noText ? (
                  <>
                    <p>{addText}</p>
                    {papers.length > 0 && back}
                  </>
                ) : (
                  <>
                    <form
                      className="bar"
                      onSubmit={(e) => {
                        e.preventDefault();
                        ask(question);
                      }}
                    >
                      <input
                        name="question"
                        required
                        aria-label="Question"
                        maxLength={500}
                        placeholder="Ask about the evidence…"
                        value={question}
                        onChange={(e) => {
                          setQuestion(e.target.value);
                          answer(null);
                        }}
                        disabled={!!busy}
                      />
                      <button
                        disabled={!!busy || !question.trim()}
                        className="primary"
                      >
                        Ask <ArrowRight />
                      </button>
                    </form>
                    <div className="prompts">
                      {prompts.map((q) => (
                        <button
                          className="pill"
                          key={q}
                          disabled={!!busy}
                          onClick={() => ask(q)}
                        >
                          {q}
                        </button>
                      ))}
                    </div>
                  </>
                )}
                {answers && (
                  <>
                    {answers.warnings.map((w) => (
                      <p key={w}>{w}</p>
                    ))}
                    {answers.claims.length > 0 && (
                      <h3>Ollama draft · check citations</h3>
                    )}
                    {answers.claims.map(([claim, id], i) => (
                      <p key={i}>
                        {claim} [{id}]
                      </p>
                    ))}
                    {!answers.rows.length && !answers.extra.length && (
                      <p>
                        No passage matched this question. Try a term from the
                        paper or attach its full text.
                      </p>
                    )}
                    {answers.rows.map((r, i) => (
                      <article key={i}>
                        <strong>
                          [{i + 1}] {r.group}
                        </strong>
                        <blockquote>
                          <Evidence text={r.text} use={r.use} />
                        </blockquote>
                        <a href={r.url || undefined}>{r.title}</a>
                      </article>
                    ))}
                    {answers.extra.map((r, i) => (
                      <article key={i}>
                        <strong>RAGFlow · unverified · {r.title}</strong>
                        <p>{r.text}</p>
                      </article>
                    ))}
                  </>
                )}
              </>
            ) : (
              <>
                {tab === "Possible reuse" && (
                  <p>
                    {rows.length
                      ? "Studies with reported limitations or errors appear first. Bold text shows possible dataset use. Verify the dataset version before citing it."
                      : "No other study explicitly linked this dataset to an experiment in the text checked. A citation alone is insufficient. " +
                        addText}
                  </p>
                )}
                {!rows.length && tab === "All papers" && (
                  <p>
                    No matches. Check Search sources or try another name in
                    Settings.
                  </p>
                )}
                {!rows.length &&
                  tab !== "All papers" &&
                  papers.length > 0 &&
                  back}
                {rows.map((p) => (
                  <article key={p.i}>
                    <div className="row">
                      <span className="tag">{p.status}</span>
                      <button
                        aria-label={
                          (list.has(p) ? "Remove from saved " : "Save ") +
                          p.title
                        }
                        aria-pressed={list.has(p)}
                        title="Save reference and evidence excerpts in this browser"
                        onClick={() => list.toggle(p, result)}
                      >
                        <Bookmark
                          fill={list.has(p) ? "currentColor" : "none"}
                        />
                        {list.has(p) ? "Saved" : "Save"}
                      </button>
                    </div>
                    <h3>
                      <a
                        href={p.url || undefined}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {p.title} {p.url && <ArrowUpRight />}
                      </a>
                    </h3>
                    <small>
                      {[p.year, ...p.authors].filter(Boolean).join(" · ")}
                    </small>
                    {p.use && (
                      <blockquote>
                        <Evidence text={p.use} use={p.use} />
                      </blockquote>
                    )}
                    {tab === "Possible reuse" && <Limitations paper={p} />}
                    <details>
                      <summary>Evidence and sources</summary>
                      {Object.entries(p.evidence).map(
                        ([k, v]) =>
                          !(
                            tab === "Possible reuse" &&
                            [limits, study].includes(k)
                          ) &&
                          v.length > 0 && (
                            <div key={k}>
                              <strong>{k}</strong>
                              {v.map((t) => (
                                <blockquote key={t}>
                                  <Evidence text={t} use={p.use} />
                                </blockquote>
                              ))}
                            </div>
                          ),
                      )}
                      {p.use &&
                        !p.abstract
                          ?.replace(/\s+/g, " ")
                          .includes(
                            p.use.split(" · ").slice(1).join(" · "),
                          ) && (
                          <blockquote>
                            <Evidence text={p.use} use={p.use} />
                          </blockquote>
                        )}
                      <p>
                        <Evidence text={p.abstract || p.source} use={p.use} />
                      </p>
                      <small>{p.reasons.join(" · ")}</small>
                      {p.open && (
                        <p>
                          <a href={p.open}>Open access via Unpaywall ↗</a>
                        </p>
                      )}
                      {p.library && (
                        <p>
                          <a href={p.library}>View in Zotero ↗</a>
                        </p>
                      )}
                      <label>
                        Check this paper’s PDF locally
                        <input
                          type="file"
                          accept=".pdf"
                          onChange={(e) => {
                            const pdf = e.target.files[0];
                            if (pdf)
                              run("Checking paper…", async () => {
                                const updated = await api("attach", {
                                  pdf,
                                  id: result.id,
                                  paper: p.i,
                                });
                                display({ ...result, ...updated });
                                list.refresh(updated.papers[p.i], updated);
                                answer(null);
                              });
                          }}
                        />
                      </label>
                    </details>
                  </article>
                ))}
              </>
            )}
          </section>
        )}
      </main>
      {modal && (
        <Dialog title={modal} close={() => show("")}>
          {modal === "Saved" ? (
            <ReadingList list={list} />
          ) : modal === "Settings" ? (
            <Settings opt={opt} set={set} enabled={enabled} />
          ) : (
            <>
              <h3>Start with a dataset</h3>
              <p>
                Search a name, accession, DOI or Zenodo record link. Add an
                alternate name in Settings if researchers use a nickname.
              </p>
              <h3>Or start with a paper</h3>
              <p>
                Upload a text PDF, check the suggested dataset and paper DOI,
                then search. Suggestions may include model names or unrelated
                identifiers.
              </p>
              <h3>Check the evidence</h3>
              <p>
                Original papers appear under the search bar. Possible reuse
                requires experimental language near the dataset name or ID.
                Verify the version and passage yourself. Citations alone do not
                establish reuse.
              </p>
              <p>
                Saved keeps bookmarks and excerpts across searches in this
                browser. Remove them from Saved when finished. Ask ranks
                passages from descriptions and possible reuse studies.
              </p>
            </>
          )}
          <button className="primary" onClick={() => show("")}>
            Done
          </button>
        </Dialog>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
