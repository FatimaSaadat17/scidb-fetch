import React, { useEffect, useRef, useState } from "react";
import { Check, ArrowUpRight, Plus } from "lucide-react";

async function send(action, session = "", records) {
  const response = await fetch("/api/zotero/" + action, {
    method: "POST",
    redirect: "error",
    cache: "no-store",
    keepalive: action === "disconnect",
    headers: {
      "X-Research": "1",
      "X-Zotero-Session": session,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ records }),
  });
  const data = await response.json();
  if (!response.ok) throw Error(data.error || "Zotero is unavailable.");
  return data;
}

export function useZotero() {
  const session = useRef("");
  const [phase, phaseTo] = useState("off");
  const [error, fail] = useState("");
  const [added, setAdded] = useState(new Set());
  const [writing, setWriting] = useState(false);
  function disconnect() {
    const id = session.current;
    session.current = "";
    if (id) send("disconnect", id).catch(() => {});
    phaseTo("off");
    fail("");
    setAdded(new Set());
    setWriting(false);
  }
  useEffect(() => {
    window.addEventListener("pagehide", disconnect);
    return () => window.removeEventListener("pagehide", disconnect);
  }, []);
  useEffect(() => {
    if (phase !== "connected") return;
    const id = session.current;
    const timer = setInterval(async () => {
      try {
        await send("status", id);
      } catch {
        if (session.current === id) {
          disconnect();
          fail("Zotero connection ended. Sign in again.");
        }
      }
    }, 30000);
    return () => clearInterval(timer);
  }, [phase]);
  async function connect() {
    fail("");
    phaseTo("starting");
    const popup = window.open("about:blank", "_blank");
    let id;
    try {
      if (!popup) throw Error("Allow pop-ups to sign in to Zotero.");
      popup.opener = null;
      const start = await send("start");
      id = start.session;
      session.current = id;
      popup.location.replace(start.url);
      phaseTo("pending");
      while (session.current === id) {
        await new Promise((done) => setTimeout(done, 1500));
        if (session.current !== id) return;
        const status = await send("status", id);
        if (session.current !== id) return;
        if (status.connected) {
          phaseTo("connected");
          popup.close();
          return;
        }
        if (popup.closed) {
          disconnect();
          return;
        }
      }
    } catch (e) {
      popup?.close();
      if (id && session.current !== id) return;
      disconnect();
      fail(e.message);
    }
  }
  async function add(records) {
    const id = session.current;
    if (
      !id ||
      writing ||
      !window.confirm(
        "Add " +
          records.length +
          " reference(s) to your personal Zotero library? Only citation metadata will be sent. Existing library items are not checked.",
      )
    )
      return;
    setWriting(true);
    fail("");
    try {
      let missing = 0;
      for (let i = 0; i < records.length; i += 50) {
        if (id !== session.current) return;
        const batch = records.slice(i, i + 50);
        const result = await send("add", id, batch);
        if (id !== session.current) return;
        const success = result.added.map((j) => batch[j]);
        missing += batch.length - success.length;
        setAdded((prev) => new Set([...prev, ...success]));
      }
      if (missing)
        fail(missing + " references could not be added. Try exporting RIS.");
    } catch (e) {
      if (id === session.current) fail(e.message);
    } finally {
      if (id === session.current) setWriting(false);
    }
  }
  return { phase, connect, disconnect, error, add, added, writing };
}

export function ZoteroSettings({ z }) {
  return (
    <div className="zotero">
      <strong>Zotero</strong>
      {z.phase === "off" ? (
        <>
          <small>
            Optional. Add citations to your personal library after confirmation.
            You can also export RIS from Saved.
          </small>
          <button type="button" className="pill" onClick={z.connect}>
            Sign in with Zotero <ArrowUpRight />
          </button>
        </>
      ) : z.phase === "connected" ? (
        <>
          <small>
            Connected for up to 30 minutes. Disconnect clears this session. To
            revoke access, visit{" "}
            <a
              href="https://www.zotero.org/settings/keys"
              target="_blank"
              rel="noreferrer"
            >
              Zotero settings ↗
            </a>
            .
          </small>
          <button type="button" disabled={z.writing} onClick={z.disconnect}>
            Disconnect Zotero
          </button>
        </>
      ) : (
        <div role="status">
          Finish sign-in on Zotero’s site.
          {z.phase === "pending" && (
            <button onClick={z.disconnect}>Cancel</button>
          )}
        </div>
      )}
      {z.error && <small role="alert">{z.error}</small>}
    </div>
  );
}

export function AddToZotero({ z, papers, bulk = false }) {
  if (z.phase !== "connected") return null;
  const remaining = papers.map((p) => p.ris).filter((r) => !z.added.has(r));
  return (
    <button
      className="z-add"
      type="button"
      disabled={z.writing || !remaining.length}
      onClick={() => z.add(remaining)}
    >
      {remaining.length ? (
        <>
          <Plus />
          {z.writing
            ? "Adding…"
            : bulk
              ? "Add all saved to Zotero"
              : "Add to Zotero"}
        </>
      ) : (
        <>
          <Check />
          Added to Zotero
        </>
      )}
    </button>
  );
}
