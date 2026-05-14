"use client";

import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Send, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { streamChat, secondsFromMMSS } from "@/lib/api";
import { emitAudioSeek } from "@/lib/audio-bus";
import { cn } from "@/lib/utils";

type Msg = { role: "user" | "assistant"; text: string };

const SUGGESTIONS = [
  "Summarize the key decisions",
  "What were the action items?",
  "Explain the main concept simply",
];

function renderWithTimestamps(text: string) {
  // Replace [MM:SS] or [HH:MM:SS] with markdown links of a known form;
  // we render those as buttons via the components map below.
  return text.replace(/\[(\d{1,2}:\d{2}(?::\d{2})?)\]/g, (_, ts) => `[\`${ts}\`](#ts-${ts})`);
}

export function RunChat({ runId }: { runId: string }) {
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
      `/api/chat/${runId}`,
      { question: q },
      {
        token: (t) => {
          const safe = typeof t === "string" ? t : String((t as any)?.text ?? "");
          setMessages((m) => {
            if (m.length === 0) return [{ role: "assistant", text: safe }];
            const copy = [...m];
            const last = copy[copy.length - 1];
            const prev = typeof last?.text === "string" ? last.text : "";
            copy[copy.length - 1] = { role: "assistant", text: prev + safe };
            return copy;
          });
        },
        done: () => setStreaming(false),
        error: (e) => {
          setMessages((m) => {
            const copy = [...m];
            if (copy.length === 0) return [{ role: "assistant", text: `Error: ${String(e)}` }];
            copy[copy.length - 1] = { role: "assistant", text: `Error: ${String(e)}` };
            return copy;
          });
          setStreaming(false);
        },
      }
    );
  }

  return (
    <div className="flex flex-col h-full min-h-0">
      <div ref={scrollRef} className="flex-1 overflow-y-auto px-1 py-4 space-y-4">
        {messages.length === 0 && !streaming && (
          <div className="text-center py-8">
            <Sparkles className="h-8 w-8 mx-auto text-gray-600 mb-3" />
            <div className="text-sm text-gray-400 mb-4">
              Ask anything about this session. Citations seek the audio.
            </div>
            <div className="flex flex-col gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  className="px-3 py-2 text-sm rounded-full border border-white/10 hover:bg-white/5 transition text-gray-300 mx-auto"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            className={cn(
              "flex",
              m.role === "user" ? "justify-end" : "justify-start"
            )}
          >
            <div
              className={cn(
                "max-w-[88%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed",
                m.role === "user"
                  ? "bg-blue-600 text-white rounded-br-sm"
                  : "bg-white/5 text-gray-100 rounded-bl-sm"
              )}
            >
              {m.role === "assistant" ? (
                <div className="prose prose-invert prose-sm max-w-none prose-p:my-1 prose-ul:my-1">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    components={{
                      a: ({ href, children }) => {
                        if (href?.startsWith("#ts-")) {
                          const ts = href.slice(4);
                          return (
                            <button
                              onClick={() => emitAudioSeek(secondsFromMMSS(ts))}
                              className="inline-flex items-center px-1.5 py-0.5 mx-0.5 rounded bg-blue-500/20 hover:bg-blue-500/30 text-blue-300 font-mono text-xs no-underline"
                            >
                              [{ts}]
                            </button>
                          );
                        }
                        return <a href={href}>{children}</a>;
                      },
                    }}
                  >
                    {renderWithTimestamps(m.text || (streaming && i === messages.length - 1 ? "▍" : ""))}
                  </ReactMarkdown>
                </div>
              ) : (
                typeof m.text === "string" ? m.text : String((m.text as any)?.text ?? "")
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="border-t border-white/10 p-3 bg-black/30">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            send(input);
          }}
          className="flex gap-2"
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
            placeholder="Ask about this session…"
            rows={1}
            className="resize-none bg-black/40 border-white/10 min-h-[40px]"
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
