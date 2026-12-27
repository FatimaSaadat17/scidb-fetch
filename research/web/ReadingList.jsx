import { AddToZotero } from "./Zotero";
import React, { useState } from "react";
import { ArrowUpRight, Trash2 } from "lucide-react";

const key = "scidb.research.saved.v1";

function readSaved() {
  try {
    const entries = JSON.parse(localStorage.getItem(key) || "[]");
    return Array.isArray(entries)
      ? entries.filter(
          (p) => typeof p?.title === "string" && typeof p.ris === "string",
        )
      : [];
  } catch {
    return [];
  }
}

function snapshot(p, result) {
  const dataset = result.title;
  const notes = [
    dataset,
    result.doi,
    p.status,
    p.title,
    p.url,
    p.open,
    p.source,
    p.reasons.join(", "),
    p.use,
    ...Object.entries(p.evidence).flatMap(([label, items]) =>
      items.map((t) => label + " — " + t),
    ),
  ]
    .filter(Boolean)
    .join("\n");
  return {
    id: p.doi || p.url || p.title,
    title: p.title,
    url: p.url,
    year: p.year,
    dataset,
    ris: p.ris,
    notes,
  };
}

export function useReadingList() {
  const [saved, setSaved] = useState(readSaved);
  const [error, setError] = useState("");
  function update(entries) {
    try {
      localStorage.setItem(key, JSON.stringify(entries));
      setError("");
    } catch {
      setError(
        "Browser storage unavailable or full. Changes only apply to this page.",
      );
    }
    setSaved(entries);
  }
  function has(p) {
    return saved.some((s) => s.id === (p.doi || p.url || p.title));
  }
  function remove(id) {
    update(saved.filter((p) => p.id !== id));
  }
  function toggle(p, result) {
    const item = snapshot(p, result);
    if (has(p)) remove(item.id);
    else update([item, ...saved]);
  }
  function refresh(p, result) {
    if (!has(p)) return;
    const item = snapshot(p, result);
    update(
      saved.map((s) =>
        s.id === item.id && s.dataset === item.dataset ? item : s,
      ),
    );
  }
  return { saved, error, has, remove, toggle, refresh };
}

function download(entries, ris) {
  const text = entries
    .map((p) => (ris ? p.ris : p.notes))
    .join(ris ? "\r\n" : "\n\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob([text], { type: "text/plain;charset=utf-8" }),
  );
  link.download = "reading-list." + (ris ? "ris" : "txt");
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export function ReadingList({ list, z }) {
  return (
    <div className="reading">
      <p>
        {list.saved.length
          ? "Bookmarks and evidence excerpts stay in this browser across searches."
          : "Choose Save on a paper to keep its reference and evidence excerpts in this browser across searches."}
      </p>
      {list.error && <p role="alert">{list.error}</p>}
      {list.saved.length > 0 && (
        <div className="row">
          <button onClick={() => download(list.saved, false)}>
            Download notes
          </button>
          <button onClick={() => download(list.saved, true)}>
            Export RIS for Zotero
          </button>
        </div>
      )}
      {list.saved.length > 0 && <AddToZotero z={z} papers={list.saved} bulk />}
      {z.error && <small role="alert">{z.error}</small>}
      {list.saved.map((p) => (
        <article key={p.id}>
          <small>{[p.year, p.dataset].filter(Boolean).join(" · ")}</small>
          <div className="row">
            <a
              href={/^https?:\/\//i.test(p.url) ? p.url : undefined}
              rel="noreferrer"
              target="_blank"
            >
              {p.title} {p.url && <ArrowUpRight />}
            </a>
            <button
              aria-label={"Remove " + p.title}
              onClick={() => list.remove(p.id)}
            >
              <Trash2 />
            </button>
          </div>
          <AddToZotero z={z} papers={[p]} />
          <details>
            <summary>Saved evidence</summary>
            <p>{p.notes}</p>
          </details>
        </article>
      ))}
    </div>
  );
}
