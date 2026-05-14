export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type RunSummary = {
  run_id: string;
  title: string;
  created_at: string | null;
  source_type: string;
  duration_seconds: number;
};

export type Notes = {
  content_type: string;
  title: string;
  tldr: string;
  key_concepts: Array<{ name: string; definition: string; importance?: string }>;
  detailed_notes: Array<{ topic: string; content: string; timestamp_start?: string | null }>;
  action_items: Array<{ person: string; task: string; deadline?: string | null }>;
  decisions: string[];
  open_questions: string[];
  diagrams: Array<{ title: string; description?: string; mermaid_code: string; related_topic?: string }>;
  glossary: Array<{ term: string; definition: string }>;
};

export type RunDetail = {
  run_id: string;
  meta: Record<string, unknown>;
  notes: Notes | null;
  notes_html: string;
  transcript: string;
  transcript_timestamped: string;
  audio_url: string | null;
};

export type JobStatus = {
  stage: "queued" | "starting" | "downloading" | "transcribing" | "extracting" | "indexing" | "done" | "failed";
  progress: number;
  message: string;
  run_id?: string;
  error?: string;
};

export async function listRuns(): Promise<RunSummary[]> {
  const r = await fetch(`${API_BASE}/api/runs`, { cache: "no-store" });
  if (!r.ok) throw new Error(`Failed to fetch runs (${r.status})`);
  return r.json();
}

export async function getRun(runId: string): Promise<RunDetail> {
  const r = await fetch(`${API_BASE}/api/runs/${runId}`, { cache: "no-store" });
  if (!r.ok) throw new Error(`Run not found`);
  return r.json();
}

export async function startProcess(opts: { file?: File; youtubeUrl?: string }): Promise<{ job_id: string }> {
  const form = new FormData();
  if (opts.file) form.append("file", opts.file);
  if (opts.youtubeUrl) form.append("youtube_url", opts.youtubeUrl);
  const r = await fetch(`${API_BASE}/api/process`, { method: "POST", body: form });
  if (!r.ok) throw new Error(`Process failed (${r.status})`);
  return r.json();
}

export async function getStatus(jobId: string): Promise<JobStatus> {
  const r = await fetch(`${API_BASE}/api/status/${jobId}`, { cache: "no-store" });
  if (!r.ok) throw new Error(`Status not found`);
  return r.json();
}

export function audioUrl(runId: string): string {
  return `${API_BASE}/api/audio/${runId}`;
}

export type ChatHit = {
  run_id?: string;
  source_name?: string;
  timestamp_start: number;
  timestamp_end?: number;
  text: string;
};

export async function streamChat(
  endpoint: string,
  body: { question: string; provider?: string },
  on: { token: (t: string) => void; citations?: (h: ChatHit[]) => void; done: () => void; error: (e: string) => void }
) {
  try {
    const url = `${API_BASE}${endpoint}`;
    const resp = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "text/event-stream" },
      body: JSON.stringify(body),
    });
    if (!resp.ok || !resp.body) {
      on.error(`HTTP ${resp.status}`);
      return;
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      // Normalize CRLF -> LF so the delimiter check is uniform across platforms.
      buf += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      let idx;
      while ((idx = buf.indexOf("\n\n")) >= 0) {
        const raw = buf.slice(0, idx);
        buf = buf.slice(idx + 2);
        const lines = raw.split("\n");
        let event = "message";
        let data = "";
        for (const ln of lines) {
          if (ln.startsWith("event:")) event = ln.slice(6).trim();
          else if (ln.startsWith("data:")) data += ln.slice(5).trim();
        }
        if (!data) continue;
        try {
          if (event === "token") {
            const obj = JSON.parse(data);
            const text =
              typeof obj?.text === "string"
                ? obj.text
                : obj?.text != null
                ? String(obj.text)
                : "";
            on.token(text);
          } else if (event === "citations" && on.citations) {
            const obj = JSON.parse(data);
            on.citations(Array.isArray(obj?.hits) ? obj.hits : []);
          } else if (event === "done") {
            on.done();
            return;
          }
        } catch (parseErr) {
          console.warn("[streamChat] parse error", parseErr, { event, data: data.slice(0, 200) });
        }
      }
    }
    on.done();
  } catch (e) {
    on.error(String(e));
  }
}

export function secondsFromMMSS(s: string): number {
  const parts = s.split(":").map((x) => parseInt(x, 10));
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return 0;
}

export function fmtMMSS(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}
