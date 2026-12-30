"use client";

import React, { useState } from "react";
import Image from "next/image";
import { AvatarState } from "./useLiveSession";
import SaralaAvatar3D from "./SaralaAvatar3D";
import { EmotionType } from "./avatar/EmotionController";

interface LiveAvatarProps {
  avatarState: AvatarState;
  audioAmplitude: number;
  emotion?: EmotionType;
  show3D: boolean;
  onToggle3D: () => void;
  onAvatarClick: () => void;
}

export default function LiveAvatar({
  avatarState,
  audioAmplitude,
  emotion = "neutral",
  show3D,
  onToggle3D,
  onAvatarClick,
}: LiveAvatarProps) {
  const [hasWebGL] = useState<boolean>(() => {
    if (typeof window === "undefined") return true;
    try {
      const canvas = document.createElement("canvas");
      return Boolean(canvas.getContext("webgl") || canvas.getContext("experimental-webgl"));
    } catch {
      return false;
    }
  });

  return (
    <div className="relative flex h-full w-full items-center justify-center overflow-hidden">
      {hasWebGL && show3D ? (
        <SaralaAvatar3D
          avatarState={avatarState}
          audioAmplitude={audioAmplitude}
          emotion={emotion}
          onAvatarClick={onAvatarClick}
        />
      ) : (
        <figure className="relative aspect-[3/4] h-full max-w-full overflow-hidden rounded-3xl">
          <Image
            src="/avatar/sarala-portrait-reference.png"
            alt="Sarala in a maroon embroidered dress and matching dupatta"
            fill
            sizes="(max-width: 640px) 100vw, 55vh"
            className="object-contain"
          />
          <figcaption className="absolute top-3 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-slate-950/85 px-3 py-1.5 text-xs font-medium text-white">
            2D portrait preview
          </figcaption>
        </figure>
      )}
      {hasWebGL && (
        <button
          type="button"
          onClick={onToggle3D}
          className="absolute top-3 left-3 z-10 rounded-full border border-white/20 bg-slate-950/90 px-3 py-1.5 text-xs font-medium text-slate-100 hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-pink-300"
        >
          {show3D ? "Show portrait" : "Show 3D preview"}
        </button>
      )}
    </div>
  );
}
