"""Gradio UI: structured notes display + per-run chat + cross-run search."""
from __future__ import annotations

import json
from pathlib import Path

import gradio as gr

import main as core
import prompts as P
import providers
from media import ACCEPTED_EXTS

DEFAULT_EMBED_MODEL = "all-MiniLM-L6-v2"

# Mermaid + clickable-timestamp script. Re-runs Mermaid whenever the DOM changes
# (Gradio re-renders gr.HTML on every update), and delegates clicks on .ts-link
# to seek the most recent <audio> element.
HEAD_HTML = """
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<script>
(function(){
  function initOnce(){ if (window.mermaid && !window.__mermaidInited) { window.mermaid.initialize({startOnLoad:false, theme:"default"}); window.__mermaidInited = true; } }
  function renderMermaid(){
    if (!window.mermaid) return;
    initOnce();
    document.querySelectorAll(".mermaid:not([data-processed])").forEach(function(el){
      try { window.mermaid.run({nodes:[el]}); el.setAttribute("data-processed","1"); }
      catch(e){ console.warn("mermaid:", e); }
    });
  }
  function seekAudio(seconds){
    var audios = document.querySelectorAll("audio");
    if (!audios.length) return;
    var a = audios[audios.length-1];
    try { a.currentTime = seconds; a.play().catch(function(){}); } catch(e){}
  }
  window.seekAudio = seekAudio;
  document.addEventListener("click", function(e){
    var t = e.target.closest && e.target.closest("a.ts-link");
    if (!t) return;
    e.preventDefault();
    var s = parseFloat(t.getAttribute("data-ts"));
    if (!isNaN(s)) seekAudio(s);
  });
  var obs = new MutationObserver(function(){ renderMermaid(); });
  document.addEventListener("DOMContentLoaded", function(){
    initOnce(); renderMermaid();
    obs.observe(document.body, {childList:true, subtree:true});
  });
  // Also try after a short delay in case Gradio mounted after DOMContentLoaded.
  setTimeout(renderMermaid, 800);
  setTimeout(renderMermaid, 2000);
})();
</script>
<style>
.ts-link{color:#0a58ca;text-decoration:none;cursor:pointer}
.ts-link:hover{text-decoration:underline}
.notes-html h1,.notes-html h2,.notes-html h3{line-height:1.2}
.notes-html .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:0.5rem;margin:0.5rem 0}
.notes-html .card{border:1px solid #e0e0e0;border-radius:6px;padding:0.6rem;background:#fafafa}
.notes-html .imp{font-size:0.75rem;padding:1px 6px;border-radius:10px;margin-left:0.3rem;background:#eee}
.notes-html .imp-high{background:#fde2e2;color:#a30000}
.notes-html .imp-medium{background:#fff2cc;color:#8a6d00}
.notes-html .imp-low{background:#e3f1e3;color:#155f15}
.notes-html table{border-collapse:collapse;width:100%;margin:0.5rem 0}
.notes-html th,.notes-html td{border:1px solid #ddd;padding:0.4rem 0.6rem;text-align:left;vertical-align:top}
.notes-html .mermaid{margin:1rem 0;text-align:center;background:#fff}
</style>
"""


def _wrap_notes(html_fragment: str) -> str:
    if not html_fragment:
        return "<div class='notes-html'><em>No notes yet. Run a transcription or load a past run.</em></div>"
    return f"<div class='notes-html'>{html_fragment}</div>"


def _render_chat_html(history: list[dict]) -> str:
    """Render chat messages as HTML so timestamp links remain clickable."""
    if not history:
        return "<div class='chat-empty'><em>Ask a question about this run.</em></div>"
    parts = ["<div class='chat-log' style='display:flex;flex-direction:column;gap:0.6rem'>"]
    for m in history:
        role = m.get("role", "user")
        text = m.get("html") or m.get("text", "")
        if role == "user":
            parts.append(
                f"<div style='align-self:flex-end;background:#dceeff;padding:0.5rem 0.7rem;border-radius:10px;max-width:85%'>{text}</div>"
            )
        else:
            parts.append(
                f"<div style='align-self:flex-start;background:#f3f3f3;padding:0.5rem 0.7rem;border-radius:10px;max-width:85%;white-space:pre-wrap'>{text}</div>"
            )
    parts.append("</div>")
    return "\n".join(parts)


def _linkify_timestamps(text: str) -> str:
    """Wrap [MM:SS] and [HH:MM:SS] markers in clickable .ts-link anchors. HTML-escapes the rest."""
    import html as _h
    import re

    pattern = re.compile(r"\[(\d{1,2}):(\d{2})(?::(\d{2}))?\]")
    out = []
    last = 0
    for m in pattern.finditer(text):
        out.append(_h.escape(text[last : m.start()]))
        a, b, c = m.group(1), m.group(2), m.group(3)
        if c:
            secs = int(a) * 3600 + int(b) * 60 + int(c)
            label = f"[{a}:{b}:{c}]"
        else:
            secs = int(a) * 60 + int(b)
            label = f"[{a}:{b}]"
        out.append(f"<a class='ts-link' href='#' data-ts='{secs}'>{label}</a>")
        last = m.end()
    out.append(_h.escape(text[last:]))
    return "".join(out)


def _linkify_global_citations(text: str) -> str:
    """For cross-run answers, citations look like [<run>: MM:SS]. Render plain (no seek)."""
    import html as _h
    return _h.escape(text)


def build_ui() -> gr.Blocks:
    ollama_models = core.get_available_models()
    whisper_models = ["tiny", "base", "small", "medium", "large-v2", "large-v3"]
    runs = core.list_runs()

    with gr.Blocks(
        title="AI-Powered Meeting Summarizer",
        analytics_enabled=False,
        head=HEAD_HTML,
    ) as demo:
        gr.Markdown("# AI-Powered Meeting Summarizer")

        # --- shared state ---
        current_run = gr.State("")
        chat_history = gr.State([])
        global_chat_history = gr.State([])

        with gr.Tabs():
            # =========== RUN TAB ===========
            with gr.Tab("Run"):
                with gr.Row():
                    with gr.Column(scale=1):
                        file_in = gr.File(
                            label="Upload audio or video",
                            file_types=ACCEPTED_EXTS,
                            file_count="single",
                            type="filepath",
                        )
                        youtube_in = gr.Textbox(
                            label="YouTube URL (used if no file is uploaded)",
                            placeholder="https://www.youtube.com/watch?v=...",
                        )
                        context_in = gr.Textbox(
                            label="Context (optional)",
                            placeholder="Any additional context for the summary",
                        )
                        with gr.Accordion("Settings", open=False):
                            provider_dd = gr.Dropdown(
                                choices=[
                                    ("Fast (cloud APIs)", "fast"),
                                    ("Local (private)", "local"),
                                ],
                                label="Provider",
                                value=providers.resolve_provider(),
                            )
                            whisper_dd = gr.Dropdown(
                                choices=whisper_models,
                                label="Whisper model",
                                value="small",
                            )
                            ollama_dd = gr.Dropdown(
                                choices=ollama_models or [core.NO_OLLAMA_PLACEHOLDER],
                                label="Ollama model",
                                value=(ollama_models[0] if ollama_models else core.NO_OLLAMA_PLACEHOLDER),
                            )
                            gpu_chk = gr.Checkbox(
                                label="Use GPU (CUDA, float16) - falls back to CPU on failure",
                                value=False,
                            )
                            embed_in = gr.Textbox(
                                label="Embedding model (sentence-transformers)",
                                value=DEFAULT_EMBED_MODEL,
                            )
                        run_btn = gr.Button("Transcribe & Generate Notes", variant="primary")
                        status_out = gr.Textbox(label="Status", interactive=False)
                    with gr.Column(scale=2):
                        with gr.Row():
                            past_runs_dd = gr.Dropdown(
                                choices=runs,
                                label="Past runs (reload from disk)",
                                value=None,
                            )
                            refresh_btn = gr.Button("Refresh", scale=0)
                        audio_player = gr.Audio(
                            label="Playback (clickable timestamps below seek this player)",
                            type="filepath",
                            interactive=False,
                        )
                        with gr.Tabs():
                            with gr.Tab("Notes"):
                                notes_html_out = gr.HTML(
                                    value=_wrap_notes(""),
                                    label="Structured notes",
                                )
                            with gr.Tab("Transcript"):
                                transcript_out = gr.Textbox(
                                    label="Transcript", show_copy_button=True, lines=18
                                )
                            with gr.Tab("Markdown"):
                                notes_md_out = gr.Code(
                                    label="notes.md (raw markdown)", language="markdown"
                                )
                        with gr.Row():
                            dl_md = gr.DownloadButton("Download notes.md", value=None)
                            dl_html = gr.DownloadButton("Download notes.html", value=None)
                            dl_txt = gr.DownloadButton("Download transcript.txt", value=None)

                gr.Markdown("### Chat with this run")
                chat_view = gr.HTML(value=_render_chat_html([]))
                with gr.Row():
                    chat_in = gr.Textbox(
                        label="Question",
                        placeholder="Ask about this run's content. Citations will be clickable.",
                        scale=4,
                    )
                    chat_btn = gr.Button("Ask", variant="primary", scale=1)
                    chat_clear = gr.Button("Clear", scale=0)

            # =========== SEARCH TAB ===========
            with gr.Tab("Search across all notes"):
                gr.Markdown(
                    "Ask a question across **all** indexed runs. Answers cite the run id and timestamp."
                )
                global_chat_view = gr.HTML(value=_render_chat_html([]))
                with gr.Row():
                    global_chat_in = gr.Textbox(
                        label="Question",
                        placeholder="What did we decide about X across meetings?",
                        scale=4,
                    )
                    global_chat_btn = gr.Button("Search", variant="primary", scale=1)
                    global_chat_clear = gr.Button("Clear", scale=0)

        # ---------- handlers ----------

        def on_run(file_path, yt_url, context, whisper, ollama, use_gpu, embed, provider):
            res = core.process_input(
                file_path, yt_url, context, whisper, ollama, use_gpu, embed, provider
            )
            if res.get("error"):
                return (
                    res["error"],
                    _wrap_notes(""),
                    "",
                    "",
                    None,
                    None, None, None,
                    gr.update(),
                    "",
                    [],
                    _render_chat_html([]),
                )
            return (
                res.get("status", "OK"),
                _wrap_notes(res.get("notes_html", "")),
                res.get("transcript", ""),
                res.get("notes_md", ""),
                res.get("audio_path"),
                res.get("notes_md_path"),
                res.get("notes_html_path"),
                res.get("transcript_path"),
                gr.update(choices=core.list_runs(), value=res.get("run_id")),
                res.get("run_id", ""),
                [],
                _render_chat_html([]),
            )

        run_btn.click(
            fn=on_run,
            inputs=[file_in, youtube_in, context_in, whisper_dd, ollama_dd, gpu_chk, embed_in, provider_dd],
            outputs=[
                status_out,
                notes_html_out,
                transcript_out,
                notes_md_out,
                audio_player,
                dl_md,
                dl_html,
                dl_txt,
                past_runs_dd,
                current_run,
                chat_history,
                chat_view,
            ],
        )

        def on_load_run(run_id):
            r = core.load_run(run_id)
            return (
                _wrap_notes(r.get("notes_html", "")),
                r.get("transcript", ""),
                r.get("notes_md", ""),
                r.get("audio_path"),
                r.get("notes_md_path"),
                r.get("notes_html_path"),
                r.get("transcript_path"),
                r.get("run_id", ""),
                [],
                _render_chat_html([]),
                "Loaded.",
            )

        past_runs_dd.change(
            fn=on_load_run,
            inputs=[past_runs_dd],
            outputs=[
                notes_html_out, transcript_out, notes_md_out, audio_player,
                dl_md, dl_html, dl_txt, current_run, chat_history, chat_view, status_out,
            ],
        )

        refresh_btn.click(
            fn=lambda: gr.update(choices=core.list_runs()),
            inputs=None, outputs=[past_runs_dd],
        )

        # ---------- chat (per-run) ----------
        def on_chat(question, history, run_id, ollama, embed, provider):
            active = providers.resolve_provider(provider)
            history = list(history or [])
            if not question or not question.strip():
                yield history, _render_chat_html(history), ""
                return
            if not run_id:
                history.append({"role": "user", "text": question, "html": _linkify_timestamps(question)})
                history.append({"role": "bot", "text": "Load a run first.", "html": "Load a run first."})
                yield history, _render_chat_html(history), ""
                return

            history.append({"role": "user", "text": question, "html": _linkify_timestamps(question)})
            yield history, _render_chat_html(history), ""

            try:
                import rag
                hits = rag.query(question, run_id=run_id, k=5, embed_model=embed or DEFAULT_EMBED_MODEL)
                if not hits:
                    history.append({"role": "bot", "text": "No relevant context found in this run.", "html": "No relevant context found in this run."})
                    yield history, _render_chat_html(history), ""
                    return
                context_str = rag.format_context(hits, include_run=False)
            except Exception as exc:
                history.append({"role": "bot", "text": f"Retrieval failed: {exc}", "html": _linkify_timestamps(f"Retrieval failed: {exc}")})
                yield history, _render_chat_html(history), ""
                return

            if active == "local" and (not ollama or ollama == core.NO_OLLAMA_PLACEHOLDER):
                msg = "No Ollama model selected; cannot answer. Showing retrieved context only:\n\n" + context_str
                history.append({"role": "bot", "text": msg, "html": _linkify_timestamps(msg)})
                yield history, _render_chat_html(history), ""
                return

            prompt = P.RAG_PROMPT.format(context=context_str, question=question)
            full = ""
            history.append({"role": "bot", "text": "", "html": ""})
            try:
                for tok in providers.stream_chat(prompt, ollama_model=ollama, provider=active):
                    full += tok
                    history[-1]["text"] = full
                    history[-1]["html"] = _linkify_timestamps(full)
                    yield history, _render_chat_html(history), ""
            except Exception as exc:
                err = f"Generation failed: {exc}"
                history[-1]["text"] = err
                history[-1]["html"] = _linkify_timestamps(err)
                yield history, _render_chat_html(history), ""

        chat_btn.click(
            fn=on_chat,
            inputs=[chat_in, chat_history, current_run, ollama_dd, embed_in, provider_dd],
            outputs=[chat_history, chat_view, chat_in],
        )
        chat_in.submit(
            fn=on_chat,
            inputs=[chat_in, chat_history, current_run, ollama_dd, embed_in, provider_dd],
            outputs=[chat_history, chat_view, chat_in],
        )
        chat_clear.click(
            fn=lambda: ([], _render_chat_html([])),
            inputs=None, outputs=[chat_history, chat_view],
        )

        # ---------- chat (global / cross-run) ----------
        def on_global_chat(question, history, ollama, embed, provider):
            active = providers.resolve_provider(provider)
            history = list(history or [])
            if not question or not question.strip():
                yield history, _render_chat_html(history), ""
                return
            history.append({"role": "user", "text": question, "html": _linkify_global_citations(question)})
            yield history, _render_chat_html(history), ""

            try:
                import rag
                hits = rag.query(question, run_id=None, k=8, embed_model=embed or DEFAULT_EMBED_MODEL)
                if not hits:
                    history.append({"role": "bot", "text": "No indexed runs match.", "html": "No indexed runs match."})
                    yield history, _render_chat_html(history), ""
                    return
                context_str = rag.format_context(hits, include_run=True)
            except Exception as exc:
                history.append({"role": "bot", "text": f"Retrieval failed: {exc}", "html": _linkify_global_citations(f"Retrieval failed: {exc}")})
                yield history, _render_chat_html(history), ""
                return

            if active == "local" and (not ollama or ollama == core.NO_OLLAMA_PLACEHOLDER):
                msg = "No Ollama model selected; showing retrieved context only:\n\n" + context_str
                history.append({"role": "bot", "text": msg, "html": _linkify_global_citations(msg)})
                yield history, _render_chat_html(history), ""
                return

            prompt = P.RAG_GLOBAL_PROMPT.format(context=context_str, question=question)
            full = ""
            history.append({"role": "bot", "text": "", "html": ""})
            try:
                for tok in providers.stream_chat(prompt, ollama_model=ollama, provider=active):
                    full += tok
                    history[-1]["text"] = full
                    history[-1]["html"] = _linkify_global_citations(full)
                    yield history, _render_chat_html(history), ""
            except Exception as exc:
                err = f"Generation failed: {exc}"
                history[-1]["text"] = err
                history[-1]["html"] = _linkify_global_citations(err)
                yield history, _render_chat_html(history), ""

        global_chat_btn.click(
            fn=on_global_chat,
            inputs=[global_chat_in, global_chat_history, ollama_dd, embed_in, provider_dd],
            outputs=[global_chat_history, global_chat_view, global_chat_in],
        )
        global_chat_in.submit(
            fn=on_global_chat,
            inputs=[global_chat_in, global_chat_history, ollama_dd, embed_in, provider_dd],
            outputs=[global_chat_history, global_chat_view, global_chat_in],
        )
        global_chat_clear.click(
            fn=lambda: ([], _render_chat_html([])),
            inputs=None, outputs=[global_chat_history, global_chat_view],
        )

    return demo


if __name__ == "__main__":
    build_ui().launch(server_name="127.0.0.1", share=False, inbrowser=True)
