"use client";

import { useEffect, useRef, useState } from "react";
import { Play, Pause, Volume2 } from "lucide-react";
import { onAudioSeek } from "@/lib/audio-bus";
import { fmtMMSS } from "@/lib/api";
import { cn } from "@/lib/utils";

export function AudioPlayer({ src }: { src: string }) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [pulse, setPulse] = useState(false);

  useEffect(() => {
    return onAudioSeek((seconds) => {
      const a = audioRef.current;
      if (!a) return;
      a.currentTime = seconds;
      a.play().catch(() => {});
      setPulse(true);
      setTimeout(() => setPulse(false), 600);
    });
  }, []);

  useEffect(() => {
    const a = audioRef.current;
    if (!a) return;
    const onTime = () => setTime(a.currentTime);
    const onMeta = () => setDuration(a.duration || 0);
    const onPlay = () => setPlaying(true);
    const onPause = () => setPlaying(false);
    a.addEventListener("timeupdate", onTime);
    a.addEventListener("loadedmetadata", onMeta);
    a.addEventListener("play", onPlay);
    a.addEventListener("pause", onPause);
    return () => {
      a.removeEventListener("timeupdate", onTime);
      a.removeEventListener("loadedmetadata", onMeta);
      a.removeEventListener("play", onPlay);
      a.removeEventListener("pause", onPause);
    };
  }, []);

  function toggle() {
    const a = audioRef.current;
    if (!a) return;
    if (a.paused) a.play(); else a.pause();
  }

  const pct = duration > 0 ? (time / duration) * 100 : 0;

  return (
    <div
      className={cn(
        "rounded-xl border bg-zinc-950 p-4 transition-all duration-300",
        pulse ? "border-blue-400 shadow-[0_0_24px_rgba(59,130,246,0.4)]" : "border-white/10"
      )}
    >
      <audio ref={audioRef} src={src} preload="metadata" />
      <div className="flex items-center gap-4">
        <button
          onClick={toggle}
          className="w-10 h-10 rounded-full bg-white text-black flex items-center justify-center hover:scale-105 transition"
        >
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4 ml-0.5" />}
        </button>
        <div className="flex-1">
          <div className="h-1 bg-white/10 rounded-full overflow-hidden cursor-pointer"
               onClick={(e) => {
                 const a = audioRef.current; if (!a) return;
                 const rect = e.currentTarget.getBoundingClientRect();
                 const ratio = (e.clientX - rect.left) / rect.width;
                 a.currentTime = ratio * duration;
               }}>
            <div className="h-full bg-white" style={{ width: `${pct}%` }} />
          </div>
          <div className="mt-2 flex justify-between text-xs font-mono">
            <span className="text-white text-base tabular-nums">{fmtMMSS(time)}</span>
            <span className="text-gray-500 tabular-nums">{fmtMMSS(duration)}</span>
          </div>
        </div>
        <Volume2 className="h-4 w-4 text-gray-500" />
      </div>
    </div>
  );
}
