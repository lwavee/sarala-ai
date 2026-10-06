"use client";

import { FileText, FileSpreadsheet, FileCode, File, Download } from "lucide-react";

interface FileAttachmentProps {
  name: string;
  size?: string;
  url?: string;
}

export function FileAttachment({ name, size, url }: FileAttachmentProps) {
  const ext = (name.split(".").pop() || "").toLowerCase();

  const getFileIcon = () => {
    switch (ext) {
      case "pdf":
        return <FileText size={18} className="text-red-400 shrink-0" />;
      case "docx":
      case "doc":
        return <FileText size={18} className="text-blue-400 shrink-0" />;
      case "xlsx":
      case "csv":
        return <FileSpreadsheet size={18} className="text-emerald-400 shrink-0" />;
      case "py":
      case "js":
      case "ts":
      case "html":
      case "css":
        return <FileCode size={18} className="text-amber-400 shrink-0" />;
      default:
        return <File size={18} className="text-slate-300 shrink-0" />;
    }
  };

  return (
    <div className="flex items-center justify-between gap-3 px-3 py-2 my-1 bg-black/25 hover:bg-black/35 border border-white/15 dark:border-white/10 rounded-xl max-w-sm w-fit transition-all shadow-sm">
      <div className="flex items-center gap-2.5 min-w-0">
        <div className="p-1.5 rounded-lg bg-white/10 shrink-0">
          {getFileIcon()}
        </div>
        <div className="flex flex-col min-w-0">
          <span className="text-xs sm:text-sm font-medium text-white/95 truncate max-w-[190px] sm:max-w-[240px]" title={name}>
            {name}
          </span>
          {size && <span className="text-[10px] text-white/70 font-mono">{size}</span>}
        </div>
      </div>

      {url && (
        <a
          href={url}
          download={name}
          target="_blank"
          rel="noopener noreferrer"
          className="p-1.5 rounded-lg text-white/70 hover:text-white hover:bg-white/10 transition-colors shrink-0 cursor-pointer"
          title={`Download ${name}`}
          aria-label={`Download ${name}`}
        >
          <Download size={14} />
        </a>
      )}
    </div>
  );
}
