"use client";

import { useState } from "react";
import { X, ZoomIn } from "lucide-react";

interface ImageAttachmentProps {
  name: string;
  url?: string;
  size?: string;
  alt?: string;
}

export function ImageAttachment({ name, url, size, alt }: ImageAttachmentProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [hasError, setHasError] = useState(false);

  const displayAlt = alt || name || "User uploaded image preview";

  return (
    <>
      <div className="relative group inline-block max-w-full my-1 rounded-xl overflow-hidden shadow-md border border-white/20 dark:border-white/10 bg-black/20">
        {!hasError && url ? (
          <div className="relative cursor-pointer overflow-hidden rounded-xl" onClick={() => setIsOpen(true)}>
            <img
              src={url}
              alt={displayAlt}
              onError={() => setHasError(true)}
              className="max-h-64 sm:max-h-72 w-auto max-w-full object-contain rounded-xl transition-transform duration-200 group-hover:scale-[1.02]"
              loading="lazy"
            />
            {/* Hover overlay hint */}
            <div className="absolute inset-0 bg-black/35 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center gap-1.5 text-white text-xs font-medium">
              <ZoomIn size={16} />
              <span>Click to enlarge</span>
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-2 px-3 py-2 text-xs text-white/90 bg-black/40 rounded-xl">
            <span className="text-base">🖼️</span>
            <div className="flex flex-col truncate">
              <span className="font-medium truncate max-w-[200px]">{name}</span>
              {size && <span className="text-[10px] opacity-70">{size}</span>}
            </div>
          </div>
        )}
      </div>

      {/* Lightbox Modal */}
      {isOpen && url && !hasError && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4 animate-fade-in"
          onClick={() => setIsOpen(false)}
        >
          <div className="relative max-w-4xl max-h-[90vh] flex flex-col items-center" onClick={(e) => e.stopPropagation()}>
            <div className="absolute -top-10 right-0 flex items-center gap-2 text-white">
              <span className="text-xs text-white/80 font-medium truncate max-w-xs">{name}</span>
              <button
                type="button"
                onClick={() => setIsOpen(false)}
                aria-label="Close enlarged image"
                className="p-1 rounded-full bg-white/20 hover:bg-white/30 text-white transition-all cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>
            <img
              src={url}
              alt={displayAlt}
              className="max-h-[85vh] max-w-full object-contain rounded-xl shadow-2xl border border-white/20"
            />
          </div>
        </div>
      )}
    </>
  );
}
