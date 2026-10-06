"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { CodeBlock } from "./CodeBlock";

interface MarkdownMessageProps {
  content: string;
  className?: string;
}

// Security: strictly validate URLs to prevent javascript: or unsafe protocols
function safeUrlTransform(uri: string): string {
  const trimmed = (uri || "").trim();
  const lower = trimmed.toLowerCase();
  if (
    lower.startsWith("javascript:") ||
    lower.startsWith("vbscript:") ||
    lower.startsWith("data:text/html")
  ) {
    return "#";
  }
  return trimmed;
}

export function MarkdownMessage({ content, className = "" }: MarkdownMessageProps) {
  if (!content) return null;

  return (
    <div className={`markdown-content text-sm sm:text-[15px] leading-relaxed break-words overflow-hidden ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        urlTransform={safeUrlTransform}
        components={{
          // Paragraphs: readable spacing without excessive gaps
          p({ children }) {
            return <p className="mb-2.5 last:mb-0 leading-relaxed">{children}</p>;
          },

          // Headings: visually distinct, consistent with Sarala AI typography
          h1({ children }) {
            return (
              <h1 className="text-lg sm:text-xl font-bold mt-3.5 mb-2 text-[var(--theme-text-primary)] border-b border-[var(--border-subtle)] pb-1">
                {children}
              </h1>
            );
          },
          h2({ children }) {
            return (
              <h2 className="text-base sm:text-lg font-bold mt-3 mb-1.5 text-[var(--theme-text-primary)]">
                {children}
              </h2>
            );
          },
          h3({ children }) {
            return (
              <h3 className="text-sm sm:text-base font-semibold mt-2.5 mb-1 text-[var(--theme-text-primary)]">
                {children}
              </h3>
            );
          },
          h4({ children }) {
            return <h4 className="text-sm font-semibold mt-2 mb-1 text-[var(--theme-text-primary)]">{children}</h4>;
          },

          // Bold & Italic
          strong({ children }) {
            return <strong className="font-bold text-[var(--theme-text-primary)]">{children}</strong>;
          },
          em({ children }) {
            return <em className="italic">{children}</em>;
          },

          // Lists: ordered, unordered, and nested
          ul({ children }) {
            return <ul className="list-disc pl-5 my-2 space-y-1">{children}</ul>;
          },
          ol({ children }) {
            return <ol className="list-decimal pl-5 my-2 space-y-1">{children}</ol>;
          },
          li({ children }) {
            return <li className="leading-relaxed pl-0.5">{children}</li>;
          },

          // Blockquotes
          blockquote({ children }) {
            return (
              <blockquote className="border-l-3 border-[var(--accent)] pl-3 py-1 my-2 bg-[var(--accent)]/10 rounded-r-lg italic text-[var(--theme-text-secondary)]">
                {children}
              </blockquote>
            );
          },

          // Code: separates inline code from fenced code blocks
          code({ node: _node, className: codeClass, children, ...props }) {
            const match = /language-(\w+)/.exec(codeClass || "");
            const isCodeBlock = Boolean(match) || (typeof children === "string" && children.includes("\n"));

            if (isCodeBlock) {
              const language = match ? match[1] : "";
              const codeString = String(children).replace(/\n$/, "");
              return <CodeBlock language={language} code={codeString} />;
            }

            // Inline code
            return (
              <code
                className="px-1.5 py-0.5 rounded-md bg-black/20 dark:bg-white/10 font-mono text-[0.875em] text-pink-400 dark:text-pink-300 font-medium select-all"
                {...props}
              >
                {children}
              </code>
            );
          },

          // Pre: fallback wrapper
          pre({ children }) {
            return <>{children}</>;
          },

          // Tables: responsive container preventing horizontal breakout
          table({ children }) {
            return (
              <div className="overflow-x-auto my-3 max-w-full rounded-xl border border-[var(--border-subtle)] bg-black/10">
                <table className="w-full text-left text-xs sm:text-sm border-collapse">
                  {children}
                </table>
              </div>
            );
          },
          thead({ children }) {
            return <thead className="bg-black/25 text-xs font-semibold text-[var(--theme-text-primary)]">{children}</thead>;
          },
          th({ children }) {
            return <th className="px-3 py-2 border-b border-[var(--border-subtle)] font-semibold">{children}</th>;
          },
          td({ children }) {
            return <td className="px-3 py-2 border-b border-[var(--border-subtle)]/40 last:border-b-0">{children}</td>;
          },

          // Links: secure external links
          a({ href, children }) {
            const isSafe = href && !href.startsWith("javascript:") && !href.startsWith("vbscript:");
            return (
              <a
                href={isSafe ? href : "#"}
                target="_blank"
                rel="noopener noreferrer"
                className="text-[var(--accent)] underline hover:opacity-80 transition-opacity font-medium break-all"
              >
                {children}
              </a>
            );
          },

          // Horizontal rule
          hr() {
            return <hr className="my-3 border-t border-[var(--border-subtle)]" />;
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
