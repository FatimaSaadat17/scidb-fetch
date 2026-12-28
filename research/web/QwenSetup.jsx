import React, { useEffect, useState } from "react";
import { Download, Check, ArrowUpRight } from "lucide-react";

const model = "qwen3.5:4b";
const headers = { "X-Research": "1" };

async function pull(signal, update) {
  const response = await fetch("/api/ollama/qwen", {
    method: "POST",
    headers: { ...headers, "Content-Type": "application/json" },
    body: JSON.stringify({ confirm: model }),
    redirect: "error",
    signal,
  });
  if (!response.ok) throw Error("Could not start the download.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += value;
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      const event = JSON.parse(line);
      if (event.error) throw Error(event.error);
      if (event.ready) return;
      update(event);
    }
  }
  throw Error("Download interrupted. Try again.");
}

export function QwenSetup({ ai, close }) {
  const [state, setState] = useState("checking");
  const [info, update] = useState({});
  const [error, fail] = useState("");
  const [attempt, check] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    setState("checking");
    fetch("/api/ollama/models", {
      headers,
      cache: "no-store",
      redirect: "error",
      signal,
    })
      .then(async (res) => {
        if (!res.ok) throw Error();
        const { models } = await res.json();
        if (!signal.aborted)
          setState(models.includes(model) ? "ready" : "available");
      })
      .catch(() => {
        if (!signal.aborted) setState("offline");
      });
    return () => controller.abort();
  }, [attempt]);
  useEffect(() => {
    if (state !== "pulling") return;
    const controller = new AbortController();
    pull(controller.signal, update)
      .then(() => {
        if (!controller.signal.aborted) setState("ready");
      })
      .catch((e) => {
        if (controller.signal.aborted) return;
        fail(e.message);
        setState("available");
      });
    return () => controller.abort();
  }, [state]);
  return (
    <div className="qwen-setup">
      <p>
        Qwen 3.5 4B runs through Ollama on this computer. It answers questions
        about the papers you find.
      </p>
      {state === "checking" && <small role="status">Checking Ollama…</small>}
      {state === "offline" && (
        <>
          <p>
            Open Ollama on this computer. If you need it,{" "}
            <a
              href="https://ollama.com/download"
              target="_blank"
              rel="noreferrer"
            >
              download Ollama <ArrowUpRight />
            </a>{" "}
            and finish installation first.
          </p>
          <button className="primary" onClick={() => check(attempt + 1)}>
            Check again
          </button>
        </>
      )}
      {state === "available" && (
        <>
          <small>
            Allow about 4 GB of disk space. Ollama will download the model from
            its registry. Keep this window open.
          </small>
          {error && <p role="alert">{error}</p>}
          <button
            className="primary"
            onClick={() => {
              fail("");
              update({});
              setState("pulling");
            }}
          >
            <Download />
            Download Qwen
          </button>
        </>
      )}
      {state === "pulling" && (
        <>
          <progress
            aria-label="Current layer download"
            max="100"
            value={info.percent}
          />
          <small role="status">
            {info.percent != null
              ? "Downloading layer · " + info.percent + "%"
              : info.status || "Starting download…"}
          </small>
        </>
      )}
      {state === "ready" && (
        <>
          <small role="status">
            <Check /> {model} is installed.
          </small>
          <button
            className="primary"
            onClick={() => {
              ai.useInstalled(model);
              close();
            }}
          >
            Use Qwen in Ask
          </button>
        </>
      )}
      <button className="skip" onClick={close}>
        {state === "pulling" ? "Stop download" : "Close"}
      </button>
    </div>
  );
}
