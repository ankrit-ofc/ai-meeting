"use client";

import { type Notes } from "@/lib/api";
import { emitAudioSeek } from "@/lib/audio-bus";
import { secondsFromMMSS } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Sparkles,
  Brain,
  Network,
  ListChecks,
  CheckCircle,
  HelpCircle,
  BookOpen,
  FileText,
} from "lucide-react";
import { MermaidDiagram } from "@/components/MermaidDiagram";
import { useState } from "react";

function TimestampLink({ ts }: { ts: string }) {
  return (
    <button
      onClick={() => emitAudioSeek(secondsFromMMSS(ts))}
      className="text-blue-400 hover:text-blue-300 font-mono text-xs px-1.5 py-0.5 rounded bg-blue-500/10 hover:bg-blue-500/20 transition ml-1"
    >
      [{ts}]
    </button>
  );
}

function SectionHeader({ icon: Icon, title }: { icon: any; title: string }) {
  return (
    <div className="flex items-center gap-2 mb-3">
      <Icon className="h-4 w-4 text-gray-400" />
      <h2 className="text-sm font-semibold uppercase tracking-wider text-gray-300">{title}</h2>
    </div>
  );
}

function toText(value: unknown): string {
  if (value == null) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (typeof value === "object") {
    const v = value as Record<string, unknown>;
    if (typeof v.text === "string") return v.text;
    if (typeof v.question === "string") return v.question;
    if (typeof v.value === "string") return v.value;
    if (typeof v.content === "string") return v.content;
    try {
      return JSON.stringify(value);
    } catch {
      return "";
    }
  }
  return String(value);
}

function importanceColor(imp?: string) {
  if (imp === "high") return "bg-red-500/15 text-red-300 border-red-500/30";
  if (imp === "medium") return "bg-amber-500/15 text-amber-300 border-amber-500/30";
  if (imp === "low") return "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";
  return "bg-white/10 text-gray-300 border-white/20";
}

export function RunNotes({ notes }: { notes: Notes }) {
  const [checked, setChecked] = useState<Record<number, boolean>>({});

  return (
    <div className="space-y-8">
      {/* TL;DR */}
      {notes.tldr && (
        <Card className="p-6 bg-gradient-to-br from-blue-500/10 to-purple-500/5 border-blue-500/20">
          <div className="flex items-center gap-2 mb-2">
            <Sparkles className="h-4 w-4 text-blue-300" />
            <span className="text-xs uppercase tracking-wider text-blue-300 font-semibold">TL;DR</span>
          </div>
          <p className="text-lg leading-relaxed">{toText(notes.tldr)}</p>
        </Card>
      )}

      {/* Key Concepts */}
      {notes.key_concepts?.length > 0 && (
        <section>
          <SectionHeader icon={Brain} title="Key concepts" />
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {notes.key_concepts.map((c, i) => (
              <Card key={i} className="p-4 bg-white/[0.02] border-white/10 hover:bg-white/[0.04] transition">
                <div className="flex items-start justify-between gap-2 mb-1.5">
                  <div className="font-medium">{toText(c.name)}</div>
                  {c.importance && (
                    <Badge variant="outline" className={importanceColor(c.importance)}>{toText(c.importance)}</Badge>
                  )}
                </div>
                <div className="text-sm text-gray-400">{toText(c.definition)}</div>
              </Card>
            ))}
          </div>
        </section>
      )}

      {/* Diagrams */}
      {notes.diagrams?.length > 0 && (
        <section>
          <SectionHeader icon={Network} title="Diagrams" />
          <div className="space-y-4">
            {notes.diagrams.map((d, i) => (
              <div key={i} className="space-y-2">
                <div className="font-medium text-gray-200">{toText(d.title)}</div>
                {d.description && <p className="text-sm text-gray-400">{toText(d.description)}</p>}
                <MermaidDiagram code={d.mermaid_code} id={`d-${i}`} />
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Detailed Notes */}
      {notes.detailed_notes?.length > 0 && (
        <section>
          <SectionHeader icon={FileText} title="Detailed notes" />
          <div className="space-y-4">
            {notes.detailed_notes.map((n, i) => (
              <div key={i} className="pl-4 border-l-2 border-white/10">
                <div className="flex items-center font-medium text-gray-200 mb-1">
                  {toText(n.topic)}
                  {n.timestamp_start && <TimestampLink ts={String(n.timestamp_start)} />}
                </div>
                <p className="text-sm text-gray-400 whitespace-pre-wrap leading-relaxed">{toText(n.content)}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Action Items */}
      {notes.action_items?.length > 0 && (
        <section>
          <SectionHeader icon={ListChecks} title="Action items" />
          <Card className="bg-white/[0.02] border-white/10 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-white/10 text-xs uppercase text-gray-500">
                  <th className="text-left px-4 py-3 w-12"></th>
                  <th className="text-left px-4 py-3">Person</th>
                  <th className="text-left px-4 py-3">Task</th>
                  <th className="text-left px-4 py-3">Deadline</th>
                </tr>
              </thead>
              <tbody>
                {notes.action_items.map((a, i) => (
                  <tr key={i} className="border-b border-white/5 last:border-0">
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={!!checked[i]}
                        onChange={(e) => setChecked({ ...checked, [i]: e.target.checked })}
                        className="rounded border-white/20 bg-transparent"
                      />
                    </td>
                    <td className="px-4 py-3 text-gray-300">{toText(a.person) || "—"}</td>
                    <td className={`px-4 py-3 ${checked[i] ? "line-through text-gray-500" : ""}`}>{toText(a.task)}</td>
                    <td className="px-4 py-3 text-gray-400">{toText(a.deadline) || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </section>
      )}

      {/* Decisions */}
      {notes.decisions?.length > 0 && (
        <section>
          <SectionHeader icon={CheckCircle} title="Decisions" />
          <ul className="space-y-2">
            {notes.decisions.map((d, i) => (
              <li key={i} className="flex gap-3 text-sm">
                <CheckCircle className="h-4 w-4 mt-0.5 text-emerald-400 shrink-0" />
                <span className="text-gray-300">{toText(d)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Open Questions */}
      {notes.open_questions?.length > 0 && (
        <section>
          <SectionHeader icon={HelpCircle} title="Open questions" />
          <ul className="space-y-2">
            {notes.open_questions.map((q, i) => (
              <li key={i} className="flex gap-3 text-sm">
                <HelpCircle className="h-4 w-4 mt-0.5 text-amber-400 shrink-0" />
                <span className="text-gray-300">{toText(q)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Glossary */}
      {notes.glossary?.length > 0 && (
        <details className="group">
          <summary className="cursor-pointer flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-gray-300 hover:text-white">
            <BookOpen className="h-4 w-4 text-gray-400" />
            Glossary
            <span className="ml-auto text-xs text-gray-500 group-open:rotate-180 transition">▾</span>
          </summary>
          <dl className="mt-3 space-y-2 pl-6">
            {notes.glossary.map((g, i) => (
              <div key={i} className="flex gap-3 text-sm">
                <dt className="font-medium text-gray-200 min-w-[120px]">{toText(g.term)}</dt>
                <dd className="text-gray-400">{toText(g.definition)}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </div>
  );
}
