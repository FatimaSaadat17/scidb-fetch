import {
  Check,
  ChevronDown,
  Sparkles,
  BookOpen,
  Cpu,
  Cloud,
  RefreshCw,
  LogOut,
  ArrowUpRight,
  LoaderCircle,
} from "lucide-react";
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
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const trigger = useRef(null);
  const locked = busy || ai.pending || ai.loading || !ai.provider;
  useEffect(() => {
    if (!open) return;
    function outside(e) {
      if (!box.current?.contains(e.target)) setOpen(false);
    }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
    };
  }, [open]);
  function navigate(e) {
    if (e.key === "Escape" && open) {
      e.preventDefault();
      close();
      return;
    }
    if (locked || !["ArrowDown", "ArrowUp"].includes(e.key)) return;
    e.preventDefault();
    const forward = e.key === "ArrowDown";
    if (!open) setOpen(true);
    requestAnimationFrame(() => {
      const items = [
        ...(box.current?.querySelectorAll(".model-menu button") || []),
      ];
      if (!items.length) return;
      const index = items.indexOf(document.activeElement);
      const next =
        index < 0
          ? forward
            ? 0
            : items.length - 1
          : (index + (forward ? 1 : -1) + items.length) % items.length;
      items[next].focus();
    });
  }
  function close() {
    setOpen(false);
    trigger.current?.focus();
  }
  const modes = [
    ...(ai.qwen ? [["qwen", "Qwen", ai.qwen + " · Local", Cpu]] : []),
    ["plan", "ChatGPT", "Sign in with your plan", Sparkles],
    ["claude", "Claude Sonnet 4.6", "Anthropic API key · Paid", Cloud],
    ["key", "GPT-4.1 mini", "OpenAI API key · Paid", Cloud],
    ["ollama", "Ollama", "Choose an installed model", Cpu],
    ["excerpts", "Source excerpts", "Read passages without AI", BookOpen],
  ];
  const [, name, , Icon = Sparkles] =
    modes.find(([id]) => id === ai.provider) || [];
  const label = ai.connected
    ? ai.models.find((m) => m.id === ai.model)?.label
    : ai.provider === "ollama" && ai.local
      ? ai.local
      : name;
  function option(id, title, hint, Glyph, active, choose) {
    return (
      <button
        key={id}
        type="button"
        aria-pressed={active}
        onClick={() => {
          close();
          choose();
        }}
      >
        <Glyph />
        <span>
          {title}
          {hint && <small>{hint}</small>}
        </span>
        {active && <Check />}
      </button>
    );
  }
  return (
    <div className="connect">
      <div ref={box} className="model-picker" onKeyDown={navigate}>
        <button
          type="button"
          className="model-trigger"
          ref={trigger}
          disabled={locked}
          aria-expanded={open && !locked}
          aria-label={"Ask model: " + (label || "Checking models")}
          onClick={() => setOpen(!open)}
        >
          <Icon />
          <span>{label || "Checking models…"}</span>
          <ChevronDown />
        </button>
        {open && !locked && (
          <div
            className="model-menu"
            role="group"
            aria-label="Choose an Ask model"
          >
            <strong>{ai.connected ? "ChatGPT plan" : "Answer with"}</strong>
            {ai.connected ? (
              <>
                {ai.models.map((m) =>
                  option(m.id, m.label, "", Sparkles, m.id === ai.model, () =>
                    ai.select(m.id),
                  ),
                )}
                <button
                  type="button"
                  onClick={() => {
                    close();
                    ai.disconnect();
                  }}
                >
                  <LogOut />
                  Disconnect
                </button>
              </>
            ) : (
              modes.map(([id, title, hint, Glyph]) =>
                option(id, title, hint, Glyph, ai.provider === id, () =>
                  ai.choose(id),
                ),
              )
            )}
          </div>
        )}
      </div>
      {ai.error && <small role="alert">{ai.error}</small>}
      {ai.provider === "plan" &&
        (ai.connected ? (
          <small className="plan-connected" role="status">
            <Check /> Connected ·{" "}
            <a
              href="https://chatgpt.com/settings/usage"
              target="_blank"
              rel="noreferrer"
            >
              Manage usage ↗
            </a>
          </small>
        ) : (
          <div className="plan-login">
            {ai.pending ? (
              <div role="status">
                <LoaderCircle className="spin" />
                <span>Finish signing in on OpenAI’s site.</span>
                {ai.phase === "pending" && (
                  <button type="button" onClick={ai.disconnect}>
                    Cancel
                  </button>
                )}
              </div>
            ) : (
              <>
                <button type="button" disabled={busy} onClick={ai.connect}>
                  <Sparkles /> Sign in with ChatGPT <ArrowUpRight />
                </button>
                <small>
                  Use your plan for up to 30 minutes. You’ll confirm before
                  sharing excerpts.
                </small>
              </>
            )}
          </div>
        ))}
      {["key", "claude"].includes(ai.provider) && (
        <small>Paid API · Enter a key for each question.</small>
      )}
      {ai.provider === "ollama" && (
        <div className="installed">
          {ai.loading ? (
            <small role="status">Checking Ollama…</small>
          ) : ai.installed.length ? (
            <select
              aria-label="Installed model"
              disabled={busy}
              value={ai.local}
              onChange={(e) => ai.setLocal(e.target.value)}
            >
              {ai.installed.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          ) : (
            !ai.error && <small>Install a chat model in Ollama.</small>
          )}
          <button
            type="button"
            aria-label="Refresh model list"
            disabled={busy || ai.loading}
            onClick={ai.refresh}
          >
            <RefreshCw />
          </button>
        </div>
      )}
      {ragflow && !["plan", "key", "claude"].includes(ai.provider) && (
        <small>RAGFlow also receives the dataset and question.</small>
      )}
    </div>
  );
}
