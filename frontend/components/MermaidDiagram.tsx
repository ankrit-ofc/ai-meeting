"use client";

import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";

let mermaidInited = false;

export function MermaidDiagram({ code, id }: { code: string; id: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const mermaid = (await import("mermaid")).default;
        if (!mermaidInited) {
          mermaid.initialize({
            startOnLoad: false,
            theme: "dark",
            themeVariables: {
              background: "#0a0a0a",
              primaryColor: "#1e293b",
              primaryTextColor: "#e2e8f0",
              primaryBorderColor: "#475569",
              lineColor: "#64748b",
            },
            securityLevel: "loose",
          });
          mermaidInited = true;
        }
        const { svg } = await mermaid.render(`m-${id}-${Date.now()}`, code);
        if (!cancelled && ref.current) {
          ref.current.innerHTML = svg;
          setError(null);
        }
      } catch (e) {
        if (!cancelled) setError(String(e));
      }
    })();
    return () => { cancelled = true; };
  }, [code, id]);

  if (error) {
    return (
      <div className="p-4 bg-red-500/5 border border-red-500/20 rounded-md text-xs text-red-300 font-mono">
        Diagram failed to render.
        <pre className="mt-2 opacity-60 whitespace-pre-wrap">{code}</pre>
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      ref={ref}
      className="w-full overflow-x-auto rounded-lg bg-zinc-950 p-4 border border-white/5 flex justify-center"
    />
  );
}
