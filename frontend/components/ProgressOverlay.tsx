"use client";

import { motion } from "framer-motion";
import { Check, Loader2, AlertTriangle } from "lucide-react";
import { Progress } from "@/components/ui/progress";
import type { JobStatus } from "@/lib/api";
import { cn } from "@/lib/utils";

const STAGES = [
  { key: "downloading", label: "Fetching source" },
  { key: "transcribing", label: "Transcribing audio" },
  { key: "extracting", label: "Extracting structured notes" },
  { key: "indexing", label: "Indexing for search" },
  { key: "done", label: "Ready" },
] as const;

function stageIndex(stage: string) {
  const i = STAGES.findIndex((s) => s.key === stage);
  return i === -1 ? 0 : i;
}

export function ProgressOverlay({ status }: { status: JobStatus | null }) {
  if (!status) return null;
  const idx = stageIndex(status.stage);
  const failed = status.stage === "failed";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center"
    >
      <motion.div
        initial={{ y: 20, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        className="w-full max-w-lg p-8 rounded-2xl border border-white/10 bg-zinc-950"
      >
        <div className="mb-6">
          <div className="text-xs uppercase tracking-wider text-gray-500 mb-1">
            Processing
          </div>
          <div className="text-xl font-medium">
            {failed ? "Something went wrong" : status.message || "Working…"}
          </div>
        </div>

        <Progress value={status.progress} className="mb-6 h-1.5" />

        <ul className="space-y-3">
          {STAGES.map((s, i) => {
            const done = !failed && (i < idx || status.stage === "done");
            const active = !failed && i === idx && status.stage !== "done";
            return (
              <li key={s.key} className="flex items-center gap-3 text-sm">
                <span
                  className={cn(
                    "w-6 h-6 rounded-full flex items-center justify-center text-xs",
                    done
                      ? "bg-emerald-500/20 text-emerald-300"
                      : active
                      ? "bg-blue-500/20 text-blue-300"
                      : "bg-white/5 text-gray-500"
                  )}
                >
                  {done ? <Check className="h-3.5 w-3.5" /> : active ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : i + 1}
                </span>
                <span className={cn(done ? "text-gray-300" : active ? "text-white" : "text-gray-500")}>
                  {s.label}
                </span>
              </li>
            );
          })}
        </ul>

        {failed && (
          <div className="mt-6 p-3 rounded-md bg-red-500/10 border border-red-500/30 text-sm text-red-200 flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 mt-0.5 shrink-0" />
            <span>{status.error || status.message || "Pipeline failed."}</span>
          </div>
        )}
      </motion.div>
    </motion.div>
  );
}
