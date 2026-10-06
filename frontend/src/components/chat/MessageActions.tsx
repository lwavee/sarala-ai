"use client";

import { useState } from "react";
import { Copy, Check, Edit2, Volume2 } from "lucide-react";

export function cleanMarkdownForClipboard(text: string): string {
  if (!text) return "";
  return text
    .replace(/```[a-zA-Z0-9_-]*\n([\s\S]*?)```/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/(\*\*|__)(.*?)\1/g, "$2")
    .replace(/(\*|_)(.*?)\1/g, "$2")
    .replace(/^#{1,6}\s+(.*)$/gm, "$1")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/^>\s?(.*)$/gm, "$1")
    .replace(/^[-*_]{3,}$/gm, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

interface MessageActionsProps {
  role: "user" | "sarla";
  text: string;
  isSpeaking?: boolean;
  onEdit?: () => void;
  onListen?: () => void;
}

export function MessageActions({
  role,
  text,
  isSpeaking = false,
  onEdit,
  onListen,
}: MessageActionsProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      const textToCopy = role === "user" ? text : cleanMarkdownForClipboard(text);
      await navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      setTimeout(() => {
        setCopied(false);
      }, 2000);
    } catch (err) {
      console.error("Failed to copy message:", err);
    }
  };

  if (role === "user") {
    return (
      <div className="flex items-center gap-1.5 mt-1.5 justify-end text-[11px] text-white/80">
        <button
          type="button"
          onClick={handleCopy}
          aria-label={copied ? "Prompt copied to clipboard" : "Copy prompt text"}
          className="flex items-center gap-1 px-2 py-0.5 rounded-md hover:bg-black/20 text-white/70 hover:text-white transition-all cursor-pointer focus:outline-hidden"
          title="Copy prompt text"
        >
          {copied ? (
            <>
              <Check size={11} className="text-emerald-300" />
              <span className="text-emerald-300">Copied</span>
            </>
          ) : (
            <>
              <Copy size={11} />
              <span>Copy</span>
            </>
          )}
        </button>

        {onEdit && (
          <button
            type="button"
            onClick={onEdit}
            aria-label="Edit message prompt"
            className="flex items-center gap-1 px-2 py-0.5 rounded-md hover:bg-black/20 text-white/70 hover:text-white transition-all cursor-pointer focus:outline-hidden"
            title="Edit prompt"
          >
            <Edit2 size={11} />
            <span>Edit</span>
          </button>
        )}
      </div>
    );
  }

  // Assistant / Sarla actions
  return (
    <div className="mt-2.5 pt-2 border-t border-[var(--border-subtle)] flex items-center justify-between text-[11px] text-[var(--theme-text-muted)] font-medium">
      <span className="text-[10px] text-[var(--theme-text-muted)] font-mono">Sarala AI</span>

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={handleCopy}
          aria-label={copied ? "Response copied to clipboard" : "Copy AI response"}
          className="p-1 px-2 min-h-[28px] rounded-lg glass-button text-[var(--theme-text-primary)] active:scale-95 transition-all flex items-center gap-1.5 cursor-pointer text-[10px]"
          title="Copy clean response"
        >
          {copied ? (
            <>
              <Check size={12} className="text-emerald-500" />
              <span className="text-emerald-500 font-medium">Copied</span>
            </>
          ) : (
            <>
              <Copy size={12} />
              <span>Copy</span>
            </>
          )}
        </button>

        {onListen && (
          <button
            type="button"
            onClick={onListen}
            aria-label="Listen in Sarala voice"
            className={`p-1 px-2.5 min-h-[28px] rounded-lg glass-button text-[var(--theme-text-primary)] active:scale-95 transition-all flex items-center gap-1.5 cursor-pointer text-[10px] ${
              isSpeaking ? "border-[var(--accent)] text-[var(--accent)] bg-[var(--accent)]/15" : ""
            }`}
            title="Listen in Sarla's Voice"
          >
            <Volume2 size={12} className={isSpeaking ? "text-[var(--accent)] animate-pulse" : "text-[var(--accent)]"} />
            <span>{isSpeaking ? "Speaking..." : "Listen"}</span>
          </button>
        )}
      </div>
    </div>
  );
}
