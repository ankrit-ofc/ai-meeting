"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { listRuns, type RunSummary } from "@/lib/api";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Plus, Search, Mic, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export function Sidebar() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const pathname = usePathname();

  async function refresh() {
    try {
      const r = await listRuns();
      setRuns(r);
    } catch {}
    setLoading(false);
  }

  useEffect(() => {
    refresh();
    const i = setInterval(refresh, 5000);
    return () => clearInterval(i);
  }, []);

  return (
    <aside className="w-72 shrink-0 border-r border-white/10 bg-black/40 flex flex-col h-screen sticky top-0">
      <div className="px-5 py-5 border-b border-white/10">
        <Link href="/" className="text-xl font-bold tracking-tight">Echo</Link>
      </div>
      <div className="px-3 py-3 flex flex-col gap-1">
        <Link
          href="/app"
          className={cn(
            "flex items-center gap-2 px-3 py-2 rounded-md text-sm transition",
            pathname === "/app" ? "bg-white/10 text-white" : "text-gray-300 hover:bg-white/5"
          )}
        >
          <Plus className="h-4 w-4" /> New session
        </Link>
        <Link
          href="/app/search"
          className={cn(
            "flex items-center gap-2 px-3 py-2 rounded-md text-sm transition",
            pathname === "/app/search" ? "bg-white/10 text-white" : "text-gray-300 hover:bg-white/5"
          )}
        >
          <Search className="h-4 w-4" /> Search across all runs
        </Link>
      </div>
      <div className="px-5 pt-4 pb-2 text-xs uppercase tracking-wider text-gray-500">
        Past sessions
      </div>
      <ScrollArea className="flex-1 px-2">
        {loading ? (
          <div className="px-3 py-2 text-sm text-gray-500 flex items-center gap-2">
            <Loader2 className="h-3 w-3 animate-spin" /> Loading…
          </div>
        ) : runs.length === 0 ? (
          <div className="px-3 py-2 text-sm text-gray-500">No sessions yet.</div>
        ) : (
          runs.map((r) => {
            const active = pathname === `/app/run/${r.run_id}`;
            return (
              <Link
                key={r.run_id}
                href={`/app/run/${r.run_id}`}
                className={cn(
                  "flex flex-col gap-0.5 px-3 py-2 rounded-md text-sm transition mb-0.5",
                  active ? "bg-white/10 text-white" : "text-gray-300 hover:bg-white/5"
                )}
              >
                <div className="flex items-center gap-2 truncate">
                  <Mic className="h-3.5 w-3.5 shrink-0 opacity-60" />
                  <span className="truncate">{r.title || r.run_id}</span>
                </div>
                <div className="text-[11px] text-gray-500 pl-5">
                  {r.created_at ? new Date(r.created_at).toLocaleString() : ""}
                </div>
              </Link>
            );
          })
        )}
      </ScrollArea>
      <div className="px-5 py-3 text-xs text-gray-600 border-t border-white/10">
        Local · runs/ folder
      </div>
    </aside>
  );
}
