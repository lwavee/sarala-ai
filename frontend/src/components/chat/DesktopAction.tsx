"use client";

import { useRef, useState } from "react";

export interface DesktopActionRequest {
  kind: "desktop_launch";
  app: "notepad" | "calculator";
  name: string;
  created_at: number;
}

export function DesktopAction({ action }: { action: DesktopActionRequest }) {
  const [status, setStatus] = useState("Waiting for your approval.");
  const [finished, setFinished] = useState(false);
  const sent = useRef(false);

  async function launch() {
    if (sent.current) return;
    sent.current = true;
    setFinished(true);
    setStatus("Sending the approved launch to Windows…");
    try {
      const response = await fetch("/api/local-desktop", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ app: action.app }),
      });
      const result = await response.json();
      setStatus(response.ok && result.status === "launched"
        ? `${result.message} · ${result.duration_ms} ms`
        : result.detail || "Windows did not confirm the launch.");
    } catch {
      setStatus("The launch result could not be confirmed. Check Windows before retrying.");
    }
  }

  return (
    <section aria-label={action.name} className="mt-3 rounded-xl border border-[var(--border-color)] bg-[var(--surface-panel)] p-3">
      <p className="font-semibold">{action.name}</p>
      <p role="status" className="mt-1 text-xs text-[var(--theme-text-secondary)]">{status}</p>
      {!finished && (
        <div className="mt-3 flex gap-2">
          <button type="button" onClick={launch} className="rounded-lg bg-[var(--accent)] px-3 py-2 text-sm font-medium text-white">Approve and launch</button>
          <button type="button" onClick={() => { sent.current = true; setFinished(true); setStatus("Cancelled."); }} className="rounded-lg border border-[var(--border-color)] px-3 py-2 text-sm">Cancel</button>
        </div>
      )}
    </section>
  );
}
