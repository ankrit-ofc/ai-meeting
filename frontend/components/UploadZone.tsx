"use client";

import { useRef, useState, DragEvent } from "react";
import { UploadCloud, Video, FileAudio } from "lucide-react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const ACCEPT = ".mp3,.wav,.m4a,.flac,.ogg,.opus,.mp4,.mkv,.mov,.webm,.avi";

export function UploadZone({
  onFile,
  onYoutube,
  disabled,
}: {
  onFile: (f: File) => void;
  onYoutube: (url: string) => void;
  disabled?: boolean;
}) {
  const [drag, setDrag] = useState(false);
  const [yt, setYt] = useState("");
  const ref = useRef<HTMLInputElement>(null);

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDrag(false);
    const f = e.dataTransfer.files?.[0];
    if (f) onFile(f);
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 w-full max-w-5xl mx-auto">
      <motion.div
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={onDrop}
        onClick={() => ref.current?.click()}
        whileHover={{ scale: 1.01 }}
        className={cn(
          "relative cursor-pointer rounded-2xl border-2 border-dashed p-12 flex flex-col items-center justify-center gap-4 transition-all min-h-[320px]",
          drag
            ? "border-blue-400 bg-blue-500/10"
            : "border-white/15 hover:border-white/30 bg-white/[0.02]",
          disabled && "opacity-50 pointer-events-none"
        )}
      >
        <motion.div
          animate={drag ? { scale: 1.1 } : { scale: 1 }}
          className="w-16 h-16 rounded-full bg-white/5 flex items-center justify-center"
        >
          <UploadCloud className="h-8 w-8" />
        </motion.div>
        <div className="text-center">
          <div className="text-lg font-medium mb-1">Drop your file here</div>
          <div className="text-sm text-gray-400">
            or click to browse. Audio, video, up to 200MB.
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs text-gray-500">
          <FileAudio className="h-3 w-3" />
          mp3 · wav · m4a · mp4 · mkv · mov · webm
        </div>
        <input
          ref={ref}
          type="file"
          accept={ACCEPT}
          className="hidden"
          onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])}
        />
      </motion.div>

      <Card className="p-10 flex flex-col gap-6 min-h-[320px] bg-white/[0.02] border-white/10">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-full bg-red-500/10 flex items-center justify-center">
            <Video className="h-6 w-6 text-red-400" />
          </div>
          <div>
            <div className="text-lg font-medium">Or paste a YouTube link</div>
            <div className="text-sm text-gray-400">We&apos;ll fetch the audio for you.</div>
          </div>
        </div>
        <Input
          placeholder="https://www.youtube.com/watch?v=…"
          value={yt}
          onChange={(e) => setYt(e.target.value)}
          disabled={disabled}
          className="bg-black/40 border-white/10 text-white"
        />
        <Button
          onClick={() => yt.trim() && onYoutube(yt.trim())}
          disabled={!yt.trim() || disabled}
          size="lg"
          className="w-full"
        >
          Process video
        </Button>
        <p className="text-xs text-gray-500 mt-auto">
          Tip: short talks (&lt;15 min) are the best demo material.
        </p>
      </Card>
    </div>
  );
}
