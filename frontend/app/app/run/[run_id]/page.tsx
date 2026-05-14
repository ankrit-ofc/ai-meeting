"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { toast } from "sonner";
import { getRun, audioUrl, type RunDetail, fmtMMSS } from "@/lib/api";
import { RunNotes } from "@/components/RunNotes";
import { RunChat } from "@/components/RunChat";
import { AudioPlayer } from "@/components/AudioPlayer";
import { RunSkeleton } from "@/components/RunSkeleton";
import { Badge } from "@/components/ui/badge";
import { Mic, Video, Clock } from "lucide-react";

export default function RunPage() {
  const params = useParams<{ run_id: string }>();
  const runId = params.run_id;
  const [run, setRun] = useState<RunDetail | null>(null);

  useEffect(() => {
    getRun(runId)
      .then(setRun)
      .catch((e) => toast.error("Failed to load run", { description: String(e) }));
  }, [runId]);

  if (!run) return <RunSkeleton />;

  const title = run.notes?.title || (run.meta as any)?.source_name || runId;
  const sourceType = (run.meta as any)?.source_type || "audio";
  const duration = Number((run.meta as any)?.duration_seconds || 0);
  const contentType = run.notes?.content_type;

  return (
    <div className="flex flex-col h-screen">
      {/* Header */}
      <div className="border-b border-white/10 px-8 py-5">
        <div className="flex items-center gap-3 mb-2">
          {sourceType === "youtube" ? (
            <Video className="h-4 w-4 text-red-400" />
          ) : (
            <Mic className="h-4 w-4 text-gray-400" />
          )}
          <h1 className="text-xl font-semibold truncate">{title}</h1>
          {contentType && (
            <Badge variant="outline" className="capitalize text-xs">{contentType}</Badge>
          )}
        </div>
        <div className="flex items-center gap-4 text-xs text-gray-500">
          <span className="flex items-center gap-1">
            <Clock className="h-3 w-3" />
            {duration > 0 ? fmtMMSS(duration) : "—"}
          </span>
          <span>{runId}</span>
        </div>
      </div>

      {/* Body */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-5 min-h-0">
        {/* Notes — 60% */}
        <div className="lg:col-span-3 overflow-y-auto p-8 border-r border-white/10">
          {run.notes ? (
            <RunNotes notes={run.notes} />
          ) : (
            <div className="text-gray-500">No notes available.</div>
          )}
        </div>

        {/* Chat + audio — 40% */}
        <div className="lg:col-span-2 flex flex-col min-h-0">
          {run.audio_url && (
            <div className="p-4 border-b border-white/10">
              <AudioPlayer src={audioUrl(runId)} />
            </div>
          )}
          <div className="flex-1 min-h-0 px-4">
            <RunChat runId={runId} />
          </div>
        </div>
      </div>
    </div>
  );
}
