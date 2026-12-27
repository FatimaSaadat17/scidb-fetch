import { datasetPattern } from "./mentions.mjs";
import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  SlidersHorizontal,
  ChevronDown,
  Zap,
  Layers,
  Settings as Gear,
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
import { Connection, useConnection } from "./Connection";
import { ReadingList, useReadingList } from "./ReadingList";

async function api(path, fields, session, key) {
  const body = new FormData();
  for (const [key, val] of Object.entries(fields || {}))
    if (val || val === 0) body.append(key, val);
  const res = await fetch("/api/" + path, {
    method: fields ? "POST" : "GET",
    headers: {
      "X-Research": "1",
      ...(key ? { "Content-Type": "application/json" } : {}),
      ...(session ? { "X-Ask-Session": session } : {}),
    },
    redirect: "error",
    cache: "no-store",
    body: key
      ? JSON.stringify({ ...fields, api_key: key })
      : fields
        ? body
        : null,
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
function SearchOptions({ opt, set, open, busy }) {
  return (
    <div
      className="filter-reveal"
      id="search-options"
      data-open={open}
      inert={!open}
    >
      <div>
        <fieldset className="discovery" disabled={busy || !open}>
          <label>
            Alternate dataset name
            <input
              type="text"
              value={opt.alias || ""}
              placeholder="e.g. RCLD"
              maxLength={80}
              onChange={(e) => set({ ...opt, alias: e.target.value })}
            />
          </label>
          {!opt.private && (
            <div role="radiogroup" aria-label="Search depth">
              Search depth
              <div className="depth" data-deep={opt.expanded}>
                {["Quick", "Deep"].map((name, i) => (
                  <label key={name}>
                    <input
                      type="radio"
                      name="depth"
                      checked={opt.expanded === Boolean(i)}
                      onChange={() => set({ ...opt, expanded: Boolean(i) })}
                    />
                    {i ? <Layers /> : <Zap />}
                    {name}
                  </label>
                ))}
              </div>
            </div>
          )}
          <small aria-live="polite" key={String(opt.expanded)}>
            {opt.private
              ? "Only your Zotero library is searched."
              : opt.expanded
                ? "Follow extra citations and check up to 12 full texts."
                : "Check up to 4 full texts for a faster search."}
          </small>
          <button
            type="button"
            onClick={() => set({ ...opt, alias: "", expanded: true })}
          >
            Reset
          </button>
        </fieldset>
      </div>
    </div>
  );
}

function Settings({ opt, set, enabled, ai, busy }) {
  const [invalidEmail, setInvalidEmail] = useState(false);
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
      <p className="kicker">Ask model</p>
      <Connection ai={ai} ragflow={opt.ragflow} busy={busy} />
      <p className="kicker">Integrations</p>
      <label className="unpaywall">
        Unpaywall email (optional)
        <input
          type="email"
          autoComplete="off"
          placeholder="you@university.edu"
          defaultValue={opt.email || ""}
          aria-describedby="unpaywall-help"
          aria-invalid={invalidEmail}
          onChange={({ target }) => {
            const valid = target.validity.valid;
            setInvalidEmail(!valid);
            set({ ...opt, email: valid ? target.value.trim() : "" });
          }}
        />
      </label>
      <small id="unpaywall-help">
        {invalidEmail
          ? "Enter a valid email or clear this field. Unpaywall is off."
          : "Find free copies of papers. Public searches share this email with Unpaywall. Refresh the page to clear it."}
      </small>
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

      {enabled ? (
        field(
          "ragflow",
          "Use RAGFlow with local answers and excerpts only",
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
function Mentions({ text, pattern }) {
  if (!text || !pattern) return text;
  return text.split(pattern).map((part, i) =>
    i % 2 ? (
      <strong className="dataset-name" key={i}>
        {part}
      </strong>
    ) : (
      part
    ),
  );
}

// Only the extractor's usage sentence gets the green background.
function Evidence({ text, use, pattern }) {
  const sentence = use?.split(" · ").slice(1).join(" · ");
  const normalized = text?.replace(/\s+/g, " ");
  const start = sentence && normalized ? normalized.indexOf(sentence) : -1;
  if (start < 0) return <Mentions text={text} pattern={pattern} />;
  return (
    <>
      <Mentions text={normalized.slice(0, start)} pattern={pattern} />
      <mark className="usage">
        <Mentions text={sentence} pattern={pattern} />
      </mark>
      <Mentions
        text={normalized.slice(start + sentence.length)}
        pattern={pattern}
      />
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
          <Mentions
            pattern={result.pattern}
            text={
              expanded || description.length <= 320
                ? description
                : description.slice(0, 320) + "…"
            }
          />{" "}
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
function Limitations({ paper, pattern }) {
  const direct = paper.evidence[limits] || [];
  const caveats = paper.evidence[study] || [];
  return (
    <section className="limitations">
      <strong>Reported limitations and errors</strong>
      {direct.length ? (
        <ul>
          {direct.map((t) => (
            <li key={t}>
              <Evidence pattern={pattern} text={t} use={paper.use} />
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
              <li key={t}>
                <Mentions text={t} pattern={pattern} />
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function App() {
  const [opt, set] = useState({ expanded: true }),
    [filters, toggleFilters] = useState(false),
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
  const ai = useConnection();
  const panel = useRef();
  const keyInput = useRef();
  const isClaude = ai.provider === "claude";
  useEffect(() => {
    answer(null);
  }, [ai.provider, ai.model, ai.local]);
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
  function find(q, sample = false, source = upload ? seed : "", options = opt) {
    reset();
    run("Checking papers and citations…", async () => {
      if (!sample && options.library === "file" && !options.csl)
        throw Error("Choose a CSL JSON file in Settings.");
      const data = await api(
        "search",
        sample
          ? { sample: true }
          : {
              ...options,
              query: q,
              seed: source,
              email: options.private ? "" : options.email,
            },
      );
      display({
        ...data,
        sample,
        pattern: datasetPattern(
          data.title,
          data.doi,
          sample ? "" : q,
          sample ? "" : options.alias,
        ),
      });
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
  function ask(questionText, key = "") {
    const question = questionText.trim();
    if (!question || busy || !ai.ready) return;
    if ((ai.provider === "key" || isClaude) && !key) {
      setQuestion(question);
      answer(null);
      show("Ask with API key");
      return;
    }
    const session = ai.phase === "plan" ? ai.session.current : "";
    const remote = !!session || !!key;
    if (
      session &&
      !window.confirm(
        "Send this question, paper titles and up to six evidence passages to OpenAI? They may include private PDF or Zotero excerpts. " +
          (ai.phase === "plan"
            ? "This uses your ChatGPT plan or credits."
            : "This uses separately billed API credits."),
      )
    )
      return;
    setQuestion(question);
    answer(null);
    run(
      isClaude
        ? "Asking Claude…"
        : remote
          ? "Asking OpenAI…"
          : ai.provider === "qwen"
            ? "Asking Qwen…"
            : ai.provider === "ollama"
              ? "Asking Ollama…"
              : "Ranking passages…",
      async () =>
        answer(
          await api(
            "ask",
            {
              question,
              provider: ai.provider,
              id: result.id,
              model: ai.provider === "ollama" ? ai.local : "",
              consent: remote ? "yes" : "",
              remote_model: session ? ai.model : "",
              hybrid: opt.hybrid,
              ragflow: !remote && opt.ragflow,
            },
            session,
            key,
          ),
        ),
    );
  }
  const papers = result?.papers || [];
  const counts = {
    "All papers": papers.length,

    "Possible reuse": papers.filter((p) => p.use).length,
  };
  const searchable = papers.filter((p) => p.searchable);
  const otherStudies = papers.filter((p) => p.study_context);
  const prompts = [];
  if (otherStudies.length)
    prompts.push("What limitations did the cited papers report?");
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
  const noText = !searchable.length && !otherStudies.length && !opt.ragflow;
  const back = (
    <button className="back" onClick={() => view("All papers")}>
      View all papers <ArrowRight />
    </button>
  );
  const addText = papers.length
    ? "Open Evidence and sources on a relevant paper and attach its PDF, or search again with an alternate dataset name in Search options."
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
            <Gear /> <span>Settings</span>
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
                <button
                  type="button"
                  aria-label="Search options"
                  title="Search options"
                  className="search-options"
                  aria-controls="search-options"
                  aria-expanded={filters}
                  data-active={!!(opt.alias || (!opt.private && !opt.expanded))}
                  onClick={() => toggleFilters(!filters)}
                >
                  <SlidersHorizontal />
                  <span>Search options</span>
                  <ChevronDown aria-hidden="true" />
                </button>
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
              <SearchOptions opt={opt} set={set} busy={!!busy} open={filters} />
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
                <div className="ask-heading">
                  <div>
                    <h3>Ask about the papers</h3>
                    <small>
                      {searchable.length} with description or reuse evidence ·{" "}
                      {otherStudies.length} related with unverified use
                    </small>
                  </div>
                  <Connection ai={ai} ragflow={opt.ragflow} busy={!!busy} />
                </div>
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
                        disabled={!!busy || !ai.ready || !question.trim()}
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
                          disabled={!!busy || !ai.ready}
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
                      <h3>{answers.source} answer</h3>
                    )}
                    {answers.claims.map(([claim, id], i) => (
                      <p key={i}>
                        {answers.rows[id - 1]?.unverified && (
                          <strong>Dataset use unverified · </strong>
                        )}
                        {claim}{" "}
                        <button
                          type="button"
                          className="citation"
                          aria-label={"Read source " + id}
                          onClick={() => {
                            const sources =
                              document.getElementById("answer-sources");
                            sources.open = true;
                            const target = document.getElementById(
                              "source-" + id,
                            );
                            target.focus({ preventScroll: true });
                            target.scrollIntoView({ block: "center" });
                          }}
                        >
                          [{id}]
                        </button>
                      </p>
                    ))}
                    {!answers.rows.length && !answers.extra.length && (
                      <p>
                        No passage matched this question. Try a term from the
                        paper or attach its full text.
                      </p>
                    )}
                    {answers.rows.length > 0 && (
                      <details
                        id="answer-sources"
                        open={!answers.claims.length}
                      >
                        <summary>
                          Source passages ({answers.rows.length})
                        </summary>
                        {answers.rows.map((r, i) => (
                          <article
                            key={i}
                            tabIndex={-1}
                            id={"source-" + (i + 1)}
                          >
                            <strong>
                              [{i + 1}] {r.group}
                            </strong>
                            <blockquote>
                              <Evidence
                                pattern={result.pattern}
                                text={r.text}
                                use={r.use}
                              />
                            </blockquote>
                            <a href={r.url || undefined}>{r.title}</a>
                          </article>
                        ))}
                      </details>
                    )}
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
                      ? "Studies with reported limitations or errors appear first. Bold names show mentions. Green shading marks possible use. Verify the dataset version before citing it."
                      : "No other study explicitly linked this dataset to an experiment in the text checked. A citation alone is insufficient. " +
                        addText}
                  </p>
                )}
                {!rows.length && tab === "All papers" && (
                  <p>
                    No matches. Check Search sources or try another name in
                    Search options.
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
                        <Evidence
                          pattern={result.pattern}
                          text={p.use}
                          use={p.use}
                        />
                      </blockquote>
                    )}
                    {tab === "Possible reuse" && (
                      <Limitations paper={p} pattern={result.pattern} />
                    )}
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
                                  <Evidence
                                    pattern={result.pattern}
                                    text={t}
                                    use={p.use}
                                  />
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
                            <Evidence
                              pattern={result.pattern}
                              text={p.use}
                              use={p.use}
                            />
                          </blockquote>
                        )}
                      {p.abstract && <strong>Abstract</strong>}
                      <p>
                        <Evidence
                          pattern={result.pattern}
                          text={p.abstract || p.source}
                          use={p.use}
                        />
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
          {modal === "Ask with API key" ? (
            <>
              <p>{question}</p>
              <p>
                Send this question, paper titles and up to six passages to{" "}
                {isClaude
                  ? "Anthropic using Claude Sonnet 4.6"
                  : "OpenAI using GPT-4.1 mini"}
                ? These may include private PDF or Zotero excerpts. API charges
                apply.
              </p>
              <label>
                {isClaude ? "Anthropic" : "OpenAI"} API key for this request
                <input
                  ref={keyInput}
                  type="password"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={700}
                  placeholder={isClaude ? "sk-ant-…" : "sk-…"}
                />
              </label>
              <small>
                Only this question will use the key. Decline any browser offer
                to save it.
              </small>
              <button
                className="primary"
                onClick={() => {
                  const field = keyInput.current;
                  if (!field.value.trim()) {
                    field.focus();
                    return;
                  }
                  const key = field.value.trim();
                  field.value = "";
                  show("");
                  ask(question, key);
                }}
              >
                Send once
              </button>
            </>
          ) : modal === "Saved" ? (
            <ReadingList list={list} />
          ) : modal === "Settings" ? (
            <Settings
              busy={!!busy}
              ai={ai}
              opt={opt}
              set={set}
              enabled={ai.ragflow}
            />
          ) : (
            <>
              <h3>Start with a dataset</h3>
              <p>
                Search a name, accession, DOI or Zenodo record link. Add an
                alternate name in Search options if researchers use a nickname.
                Search checks paper indexes and available text. Your Ask model
                only reads retrieved evidence when you ask a question.
              </p>
              <h3>Or start with a paper</h3>
              <p>
                Upload a text PDF, check the suggested dataset and paper DOI,
                then search. Suggestions may include model names or unrelated
                identifiers.
              </p>
              <h3>Check the evidence</h3>
              <p>
                Bold text marks dataset names and identifiers. Green shading
                marks possible use. Possible reuse requires experimental
                language near the dataset name or ID. Verify the version and
                passage yourself. Citations alone do not establish reuse.
              </p>
              <p>
                Saved keeps bookmarks and excerpts across searches in this
                browser. Remove them from Saved when finished. Ask ranks
                passages from descriptions and possible reuse studies. For
                questions about limitations it also checks cited studies, with
                unverified use labeled separately.
              </p>
            </>
          )}

          <button className="primary" onClick={() => show("")}>
            {modal === "Ask with API key" ? "Cancel" : "Done"}
          </button>
        </Dialog>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
