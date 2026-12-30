"use client";

import { useState } from "react";

export interface BrowserActionRequest {
  kind: "browser_navigation";
  name: string;
  url: string;
  query: string;
  created_at: number;
}

interface ActionStep {
  label: string;
  status: "completed" | "failed" | "warning" | "running";
}

function approvedDestination(raw: string): URL | null {
  try {
    const url = new URL(raw);
    if (url.protocol !== "https:" || url.username || url.password) return null;
    if (["localhost", "127.0.0.1", "0.0.0.0"].includes(url.hostname)) return null;
    return url;
  } catch {
    return null;
  }
}

export function BrowserAction({ action }: { action: BrowserActionRequest }) {
  const [status, setStatus] = useState<"awaiting_permission" | "executing" | "completed" | "failed" | "cancelled">("awaiting_permission");
  const [result, setResult] = useState("");
  const [duration, setDuration] = useState<number>();
  const [steps, setSteps] = useState<ActionStep[]>([
    { label: "Understanding request", status: "completed" },
    { label: "Selecting browser tool", status: "completed" },
    { label: "Validating destination", status: approvedDestination(action.url) ? "completed" : "failed" },
  ]);
  const destination = approvedDestination(action.url);

  async function launch() {
    if (!destination || status !== "awaiting_permission") return;
    setStatus("executing");
    setSteps((prev) => [...prev, { label: `Opening ${action.name}...`, status: "running" }]);
    const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    try {
      const res = await fetch(`${apiBase}/api/browser/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: destination.href, query: action.query, name: action.name }),
      });
      const data = await res.json();
      setDuration(data.duration_ms);
      if (Array.isArray(data.steps)) {
        setSteps([
          { label: "Understanding request", status: "completed" },
          { label: "Selecting browser tool", status: "completed" },
          ...data.steps,
        ]);
      }
      if (res.ok && data.status === "completed") {
        setStatus("completed");
        setResult(data.message || "Opened in browser and verified.");
      } else {
        setStatus("failed");
        setResult(data.error || data.detail || "Browser execution failed.");
      }
    } catch (err) {
      setStatus("failed");
      setResult(err instanceof Error ? err.message : "Could not reach backend to execute browser action.");
    }
  }

  return (
    <section aria-label={action.name} className="mt-3 rounded-xl border border-[var(--border-color)] bg-[var(--surface-panel)] p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="font-semibold">{action.name}</p>
        <span className="text-xs text-[var(--theme-text-secondary)]">
          {new Date(action.created_at).toLocaleTimeString()}
          {duration !== undefined && ` · ${duration} ms`}
        </span>
      </div>
      {action.query && <p className="mt-0.5 break-words text-sm text-[var(--theme-text-secondary)]">Query: {action.query}</p>}
      <ul className="mt-2 space-y-1 text-xs">
        {steps.map((s, i) => (
          <li key={i} className="flex items-center gap-2">
            <span>{s.status === "completed" ? "✓" : s.status === "failed" ? "✗" : s.status === "warning" ? "!" : "…"}</span>
            <span>{s.label}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-[var(--theme-text-secondary)]" role="status">
        {!destination ? "The destination failed validation." : result || (status === "executing" ? "Executing..." : status === "cancelled" ? "Cancelled." : "Waiting for your approval.")}
      </p>
      {destination && status === "awaiting_permission" && (
        <div className="mt-3 flex gap-2">
          <button type="button" onClick={launch} className="rounded-lg bg-[var(--accent)] px-3 py-2 text-sm font-medium text-white">Approve and open</button>
          <button type="button" onClick={() => { setStatus("cancelled"); setResult("Cancelled."); }} className="rounded-lg border border-[var(--border-color)] px-3 py-2 text-sm">Cancel</button>
        </div>
      )}
    </section>
  );
}
