import React, { useState, useRef, useEffect } from "react";

async function request(action, session = "") {
  const res = await fetch("/api/ai/" + action, {
    method: "POST",
    headers: {
      "X-Research": "1",
      "Content-Type": "application/json",
      ...(session ? { "X-Ask-Session": session } : {}),
    },
    keepalive: action === "disconnect",
    cache: "no-store",
    redirect: "error",
  });
  const data = await res.json();
  if (!res.ok || data.error)
    throw Error(data.error || "Connection unavailable.");
  return data;
}

export function useConnection() {
  const session = useRef("");
  const [phase, setPhase] = useState("off"),
    [error, fail] = useState(""),
    [models, choices] = useState([]),
    [model, select] = useState("");
  const [provider, setProvider] = useState("");
  const [qwen, setQwen] = useState("");
  const [ragflow, setRagflow] = useState(false);
  useEffect(() => {
    let active = true;
    fetch("/api/options", {
      headers: { "X-Research": "1" },
      cache: "no-store",
      redirect: "error",
    })
      .then((res) => res.json())
      .then((data) => {
        if (!active) return;
        setQwen(data.qwen || "");
        setRagflow(!!data.ragflow);
        setProvider(data.qwen ? "qwen" : "excerpts");
      })
      .catch(() => {
        if (active) setProvider("excerpts");
      });
    return () => {
      active = false;
    };
  }, []);
  const [local, setLocal] = useState("");
  const [installed, setInstalled] = useState([]);
  const [loading, setLoading] = useState(false);
  const connected = phase === "plan";
  const pending = phase === "pending" || phase === "starting";
  async function refresh() {
    setLoading(true);
    fail("");
    try {
      const res = await fetch("/api/ollama/models", {
        headers: { "X-Research": "1" },
        cache: "no-store",
        redirect: "error",
      });
      const data = await res.json();
      if (!res.ok) throw Error(data.error);
      setInstalled(data.models);
      setLocal((old) =>
        data.models.includes(old) ? old : data.models[0] || "",
      );
    } catch {
      setLocal("");
      setInstalled([]);
      fail("Open Ollama on this computer, then refresh the model list.");
    } finally {
      setLoading(false);
    }
  }
  function choose(value) {
    if (connected || pending || loading) return;
    fail("");
    setProvider(value);
    if (value === "ollama") refresh();
  }
  useEffect(() => {
    const clear = () => {
      const id = session.current;
      session.current = "";
      setPhase("off");
      setProvider("excerpts");
      choices([]);
      select("");
      if (id) request("disconnect", id).catch(() => {});
    };
    window.addEventListener("pagehide", clear);
    return () => window.removeEventListener("pagehide", clear);
  }, []);
  async function disconnect() {
    const id = session.current;
    session.current = "";
    setPhase("off");
    choices([]);
    select("");
    fail("");
    if (!id) return;
    try {
      if ((await request("disconnect", id)).revoked) return;
    } catch {}
    fail(
      "Disconnected here. Remote revocation was not confirmed. Check your OpenAI settings.",
    );
  }
  useEffect(() => {
    if (phase !== "plan") return;
    const timer = setInterval(async () => {
      const id = session.current;
      try {
        await request("status", id);
      } catch {
        if (id === session.current) {
          await disconnect();
          fail("Connection ended. Reconnect to use OpenAI.");
        }
      }
    }, 30000);
    return () => clearInterval(timer);
  }, [phase]);
  async function connect() {
    if (phase !== "off") return;
    setPhase("starting");
    fail("");
    let popup;
    try {
      popup = window.open("about:blank", "_blank");
      if (!popup)
        throw Error("Allow a pop-up for this local dashboard to continue.");
      popup.opener = null;
      let data = await request("start");
      popup.location.replace(data.url);
      const id = data.session;
      session.current = id;
      if (popup) {
        setPhase("pending");
        do {
          await new Promise((done) => setTimeout(done, 1500));
          if (session.current !== id) return;
          data = await request("status", id);
          if (session.current !== id) return;
        } while (!data.models.length);
      }
      choices(data.models);
      select(data.models[0].id);
      setPhase("plan");
    } catch (e) {
      if (popup && !popup.closed) popup.close();
      await disconnect();
      fail(e.message || "Could not connect.");
    }
  }
  return {
    session,
    phase,
    error,
    models,
    model,
    select,
    connected,
    disconnect,
    connect,
    provider,
    qwen,
    ragflow,
    choose,
    installed,
    local,
    setLocal,
    refresh,
    loading,
    pending,
    ready: !provider
      ? false
      : provider === "plan"
        ? connected
        : provider === "ollama"
          ? Boolean(local) && !loading
          : true,
  };
}

export function Connection({ ai, ragflow, busy = false }) {
  return (
    <section className="connect">
      <div className="answer-mode">
        <strong>{ai.connected ? "ChatGPT" : "Answer with"}</strong>
        {ai.connected ? (
          <>
            <select
              aria-label="OpenAI model"
              value={ai.model}
              disabled={busy}
              onChange={(e) => ai.select(e.target.value)}
            >
              {ai.models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
            <button type="button" onClick={ai.disconnect}>
              Disconnect
            </button>
          </>
        ) : (
          <select
            aria-label="Answer with"
            value={ai.provider}
            disabled={!ai.provider || ai.pending || ai.loading || busy}
            onChange={(e) => ai.choose(e.target.value)}
          >
            {!ai.provider && <option value="">Checking models…</option>}
            {ai.qwen && <option value="qwen">Qwen · no sign-in</option>}
            <option value="plan">ChatGPT · sign in</option>
            <option value="claude">Claude Sonnet 4.6 · API key</option>
            <option value="key">OpenAI API · pay per use</option>
            <option value="ollama">Choose an Ollama model</option>
            <option value="excerpts">Source excerpts only</option>
          </select>
        )}
        {ai.phase === "pending" && (
          <button type="button" onClick={ai.disconnect}>
            Cancel
          </button>
        )}
      </div>
      {ai.provider === "qwen" && (
        <small>
          {ai.qwen} runs on this server through Ollama. No API key or credits
          needed.
        </small>
      )}
      {ai.provider === "claude" && (
        <small>
          Enter an Anthropic API key for each question. You’ll confirm before
          sharing excerpts. API charges apply.
        </small>
      )}
      {ai.error && <p role="alert">{ai.error}</p>}
      {ai.provider === "excerpts" && (
        <small>
          Read passages from the papers. No AI account or model required.
        </small>
      )}
      {ai.provider === "plan" &&
        (ai.connected ? (
          <small>
            Using ChatGPT plan only ·{" "}
            <a
              href="https://chatgpt.com/settings/usage"
              target="_blank"
              rel="noreferrer"
            >
              Manage usage ↗
            </a>
            . Disconnect to switch providers.
          </small>
        ) : ai.pending ? (
          <p role="status">
            Finish sign-in on OpenAI’s website and return here.
          </p>
        ) : (
          <>
            <small>
              Draft a cited answer using your eligible ChatGPT plan. You’ll
              confirm before sending excerpts to OpenAI.
            </small>
            <button
              type="button"
              className="primary chatgpt"
              onClick={ai.connect}
            >
              Continue with ChatGPT
            </button>
          </>
        ))}
      {ai.provider === "key" && (
        <small>
          Use GPT-4.1 mini with separate API billing. You’ll enter your key and
          confirm sharing excerpts for each question.
        </small>
      )}
      {ai.provider === "ollama" && (
        <>
          <small>
            Draft a cited answer using a model installed on your computer. No
            GPT account or API charges. Speed depends on your hardware.
          </small>
          {ai.loading ? (
            <small role="status">Checking Ollama…</small>
          ) : ai.installed.length ? (
            <label>
              Installed model
              <select
                value={ai.local}
                onChange={(e) => ai.setLocal(e.target.value)}
              >
                {ai.installed.map((name) => (
                  <option key={name}>{name}</option>
                ))}
              </select>
            </label>
          ) : (
            !ai.error && (
              <small>Install a local chat model in Ollama, then refresh.</small>
            )
          )}
          <button type="button" disabled={ai.loading} onClick={ai.refresh}>
            Refresh model list
          </button>
        </>
      )}
      {ragflow && !["plan", "key", "claude"].includes(ai.provider) && (
        <small>
          RAGFlow also receives the dataset and question in this mode.
        </small>
      )}
    </section>
  );
}
