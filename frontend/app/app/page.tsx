"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { UploadZone } from "@/components/UploadZone";
import { ProgressOverlay } from "@/components/ProgressOverlay";
import { startProcess, getStatus, type JobStatus } from "@/lib/api";

export default function NewSessionPage() {
  const router = useRouter();
  const [jobId, setJobId] = useState<string | null>(null);
  const [status, setStatus] = useState<JobStatus | null>(null);

  async function handleStart(opts: { file?: File; youtubeUrl?: string }) {
    try {
      const { job_id } = await startProcess(opts);
      setJobId(job_id);
    } catch (e) {
      toast.error("Failed to start", { description: String(e) });
    }
  }

  useEffect(() => {
    if (!jobId) return;
    let cancelled = false;
    async function poll() {
      try {
        const s = await getStatus(jobId!);
        if (cancelled) return;
        setStatus(s);
        if (s.stage === "done" && s.run_id) {
          router.push(`/app/run/${s.run_id}`);
          return;
        }
        if (s.stage === "failed") return;
        setTimeout(poll, 1000);
      } catch {
        if (!cancelled) setTimeout(poll, 2000);
      }
    }
    poll();
    return () => { cancelled = true; };
  }, [jobId, router]);

  return (
    <div className="p-10 lg:p-16">
      <div className="max-w-5xl mx-auto mb-10">
        <h1 className="text-3xl font-semibold mb-2">Start a new session</h1>
        <p className="text-gray-400">
          Drop a file or paste a YouTube link. We&apos;ll transcribe, structure, and index it.
        </p>
      </div>
      <UploadZone
        disabled={!!jobId && status?.stage !== "failed"}
        onFile={(file) => handleStart({ file })}
        onYoutube={(youtubeUrl) => handleStart({ youtubeUrl })}
      />
      {jobId && <ProgressOverlay status={status} />}
    </div>
  );
}
