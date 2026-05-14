"use client";

import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Send, Search as SearchIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { streamChat, type ChatHit, fmtMMSS } from "@/lib/api";
import { cn } from "@/lib/utils";

type Msg = { role: "user" | "assistant"; text: string; citations?: ChatHit[] };

export default function GlobalSearchPage() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function send(q: string) {
    if (!q.trim() || streaming) return;
    setMessages((m) => [...m, { role: "user", text: q }, { role: "assistant", text: "" }]);
    setInput("");
    setStreaming(true);

    await streamChat(
      `/api/chat/global`,
      { question: q },
      {
        citations: (hits) =>
          setMessages((m) => {
            const copy = [...m];
            copy[copy.length - 1] = { ...copy[copy.length - 1], citations: hits };
            return copy;
          }),
        token: (t) =>
          setMessages((m) => {
            const copy = [...m];
            copy[copy.length - 1] = { ...copy[copy.length - 1], text: copy[copy.length - 1].text + t };
            return copy;
          }),
        done: () => setStreaming(false),
        error: (e) => {
          setMessages((m) => {
            const copy = [...m];
            copy[copy.length - 1] = { ...copy[copy.length - 1], text: `Error: ${e}` };
            return copy;
          });
          setStreaming(false);
        },
      }
    );
  }

  return (
    <div className="flex flex-col h-screen">
      <div className="border-b border-white/10 px-8 py-5">
        <div className="flex items-center gap-3 mb-1">
          <SearchIcon className="h-5 w-5 text-gray-400" />
          <h1 className="text-xl font-semibold">Search across all sessions</h1>
        </div>
        <p className="text-sm text-gray-400">
          Ask anything that spans your runs. Each citation links back to a session and a timestamp.
        </p>
      </div>

      <div ref={scrollRef} className="flex-1 overflow-y-auto px-8 py-6 max-w-4xl mx-auto w-full space-y-6">
        {messages.length === 0 && (
          <div className="text-center py-16">
            <SearchIcon className="h-10 w-10 mx-auto text-gray-700 mb-3" />
            <div className="text-gray-400 mb-6">
              Ask something across every session you&apos;ve processed.
            </div>
            <div className="flex flex-wrap justify-center gap-2">
              {[
                "What did we decide about pricing across meetings?",
                "Summarize all action items assigned to me",
                "Which concepts came up most often in the lectures?",
              ].map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  className="px-3 py-1.5 text-sm rounded-full border border-white/10 hover:bg-white/5 text-gray-300 transition"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) => (
          <div key={i} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
            <div
              className={cn(
                "max-w-[85%] px-4 py-3 rounded-2xl text-sm leading-relaxed",
                m.role === "user"
                  ? "bg-blue-600 text-white rounded-br-sm"
                  : "bg-white/5 text-gray-100 rounded-bl-sm"
              )}
            >
              {m.role === "assistant" ? (
                <>
                  <div className="prose prose-invert prose-sm max-w-none">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {m.text || (streaming && i === messages.length - 1 ? "▍" : "")}
                    </ReactMarkdown>
                  </div>
                  {m.citations && m.citations.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-white/10 space-y-1.5">
                      <div className="text-[10px] uppercase tracking-wider text-gray-500">Sources</div>
                      {m.citations.slice(0, 5).map((h, j) => (
                        <a
                          key={j}
                          href={`/app/run/${h.run_id}`}
                          className="block text-xs text-gray-400 hover:text-blue-300 transition truncate"
                        >
                          <span className="font-mono text-blue-400">[{fmtMMSS(h.timestamp_start)}]</span>{" "}
                          {h.source_name || h.run_id}
                        </a>
                      ))}
                    </div>
                  )}
                </>
              ) : (
                m.text
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="border-t border-white/10 p-4 bg-black/30">
        <form
          onSubmit={(e) => { e.preventDefault(); send(input); }}
          className="flex gap-2 max-w-4xl mx-auto"
        >
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send(input);
              }
            }}
            placeholder="What did we decide about… ?"
            rows={1}
            className="resize-none bg-black/40 border-white/10 min-h-[44px]"
            disabled={streaming}
          />
          <Button type="submit" size="icon" disabled={streaming || !input.trim()}>
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </div>
    </div>
  );
}
