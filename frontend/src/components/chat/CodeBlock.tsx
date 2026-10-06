"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

interface CodeBlockProps {
  language?: string;
  code: string;
}

export function CodeBlock({ language, code }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);

  const cleanCode = typeof code === "string" ? code.replace(/\n$/, "") : String(code || "");
  const displayLang = language ? language.toLowerCase() : "code";

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(cleanCode);
      setCopied(true);
      setTimeout(() => {
        setCopied(false);
      }, 2000);
    } catch (err) {
      console.error("Failed to copy code to clipboard:", err);
    }
  };

  return (
    <div className="relative my-3 rounded-xl overflow-hidden border border-white/15 dark:border-white/10 bg-[#0d1117] text-slate-100 shadow-md group">
      {/* Code Header */}
      <div className="flex items-center justify-between px-3.5 py-1.5 bg-[#161b22] border-b border-white/10 text-xs text-slate-400 font-mono select-none">
        <span className="capitalize text-slate-300 font-medium tracking-wide">
          {displayLang}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          aria-label={copied ? "Code copied to clipboard" : "Copy code to clipboard"}
          className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-sans text-slate-300 hover:text-white bg-white/5 hover:bg-white/10 active:scale-95 transition-all cursor-pointer focus:outline-hidden focus:ring-1 focus:ring-[var(--accent)]"
        >
          {copied ? (
            <>
              <Check size={13} className="text-emerald-400" />
              <span className="text-emerald-400 font-medium">Copied</span>
            </>
          ) : (
            <>
              <Copy size={13} />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>

      {/* Code Content */}
      <div className="overflow-x-auto custom-scrollbar p-3.5 sm:p-4 text-xs sm:text-[13px] font-mono leading-relaxed bg-[#0d1117]">
        <pre className="m-0 p-0 font-mono text-slate-100 whitespace-pre">
          <code>{cleanCode}</code>
        </pre>
      </div>
    </div>
  );
}
