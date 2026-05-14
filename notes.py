"""Structured notes: JSON validation, Markdown rendering, HTML export."""
from __future__ import annotations

import html as _html
import json
import re

REQUIRED_KEYS = {
    "content_type", "title", "tldr", "key_concepts", "detailed_notes",
    "action_items", "decisions", "open_questions", "diagrams", "glossary",
}
LIST_KEYS = [
    "key_concepts", "detailed_notes", "action_items", "decisions",
    "open_questions", "diagrams", "glossary",
]


def _strip_code_fences(s: str) -> str:
    s = s.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", s, re.DOTALL)
    return m.group(1).strip() if m else s


def _extract_first_json_object(s: str) -> str | None:
    s = _strip_code_fences(s)
    depth = 0
    start = -1
    in_str = False
    esc = False
    for i, c in enumerate(s):
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0 and start >= 0:
                return s[start : i + 1]
    return None


def _coerce_to_text(value) -> str:
    """Flatten an LLM-emitted value into a plain string.

    Some local models return objects like {"text": "..."} or {"question": "..."}
    where the schema expects a bare string. Accept the common variants instead
    of letting them bubble through to the frontend.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, dict):
        for key in ("text", "question", "value", "content", "decision", "name"):
            v = value.get(key)
            if isinstance(v, str):
                return v
        try:
            return json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            return ""
    if isinstance(value, list):
        return " ".join(_coerce_to_text(v) for v in value)
    return str(value)


def _normalize_notes(obj: dict) -> dict:
    """Coerce known-bad LLM shapes into the schema the UI expects."""
    string_list_keys = ("decisions", "open_questions")
    for key in string_list_keys:
        items = obj.get(key)
        if isinstance(items, list):
            obj[key] = [_coerce_to_text(item) for item in items if _coerce_to_text(item)]
    return obj


def parse_notes_json(raw: str) -> tuple[dict | None, str]:
    """Returns (notes_dict, error). notes_dict is None if invalid."""
    candidate = _extract_first_json_object(raw)
    if candidate is None:
        return None, "Could not find a JSON object in the response."
    try:
        obj = json.loads(candidate)
    except json.JSONDecodeError as e:
        return None, f"JSON parse error: {e}"
    if not isinstance(obj, dict):
        return None, "Top-level JSON value is not an object."
    missing = REQUIRED_KEYS - set(obj.keys())
    if missing:
        return None, f"Missing required keys: {sorted(missing)}"
    for k in LIST_KEYS:
        if not isinstance(obj.get(k), list):
            return None, f"Field '{k}' must be an array."
    return _normalize_notes(obj), ""


def fallback_notes(summary_text: str, title: str = "Notes") -> dict:
    """Build a minimal valid notes dict from a plain summary string."""
    return {
        "content_type": "other",
        "title": title,
        "tldr": summary_text.strip()[:500],
        "key_concepts": [],
        "detailed_notes": [
            {"topic": "Summary", "content": summary_text.strip(), "timestamp_start": None}
        ],
        "action_items": [],
        "decisions": [],
        "open_questions": [],
        "diagrams": [],
        "glossary": [],
    }


def generate_notes_anthropic(
    transcript_with_ts: str, max_retries: int = 2
) -> tuple[dict | None, str]:
    """Generate structured notes via Claude Haiku. Returns (notes_or_None, raw)."""
    import os
    from anthropic import Anthropic

    from prompts import (
        STRUCTURED_NOTES_API_SYSTEM,
        build_structured_notes_api_prompt,
    )

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set; cannot use fast notes generation.")
    client = Anthropic(api_key=api_key)
    feedback = ""
    last_raw = ""
    for _ in range(max_retries + 1):
        user_prompt = build_structured_notes_api_prompt(transcript_with_ts, feedback)
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=8000,
            system=STRUCTURED_NOTES_API_SYSTEM,
            messages=[{"role": "user", "content": user_prompt}],
        )
        last_raw = "".join(
            getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text"
        )
        obj, err = parse_notes_json(last_raw)
        if obj is not None:
            return obj, last_raw
        feedback = err
    return None, last_raw


def generate_notes_gemini(
    transcript_with_ts: str, max_retries: int = 2
) -> tuple[dict | None, str]:
    """Generate structured notes via Gemini 2.0 Flash. Returns (notes_or_None, raw).

    Uses response_mime_type="application/json" so the model is constrained to emit JSON.
    """
    import os
    import google.generativeai as genai

    from prompts import (
        STRUCTURED_NOTES_API_SYSTEM,
        build_structured_notes_api_prompt,
    )

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set; cannot use fast notes generation.")
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        "gemini-2.0-flash",
        system_instruction=STRUCTURED_NOTES_API_SYSTEM,
        generation_config={
            "response_mime_type": "application/json",
            "max_output_tokens": 8192,
        },
    )

    feedback = ""
    last_raw = ""
    for _ in range(max_retries + 1):
        user_prompt = build_structured_notes_api_prompt(transcript_with_ts, feedback)
        resp = model.generate_content(user_prompt)
        last_raw = (getattr(resp, "text", "") or "").strip()
        obj, err = parse_notes_json(last_raw)
        if obj is not None:
            return obj, last_raw
        feedback = err
    return None, last_raw


def render_notes_markdown(notes: dict) -> str:
    """JSON -> Markdown (Mermaid blocks rendered as fenced ```mermaid)."""
    out: list[str] = []
    title = notes.get("title") or "Notes"
    out.append(f"# {title}\n")
    ct = notes.get("content_type", "")
    if ct:
        out.append(f"_Content type: {ct}_\n")
    if notes.get("tldr"):
        out.append("## TL;DR\n")
        out.append(notes["tldr"].strip() + "\n")

    kc = notes.get("key_concepts") or []
    if kc:
        out.append("## Key Concepts\n")
        for c in kc:
            imp = c.get("importance", "")
            tag = f" _(importance: {imp})_" if imp else ""
            out.append(f"- **{c.get('name','')}**{tag} - {c.get('definition','')}")
        out.append("")

    dn = notes.get("detailed_notes") or []
    if dn:
        out.append("## Detailed Notes\n")
        for n in dn:
            ts = n.get("timestamp_start")
            ts_md = f" `[{ts}]`" if ts else ""
            out.append(f"### {n.get('topic','')}{ts_md}\n")
            out.append((n.get("content", "") or "").strip() + "\n")

    diagrams = notes.get("diagrams") or []
    if diagrams:
        out.append("## Diagrams\n")
        for d in diagrams:
            out.append(f"### {d.get('title','')}\n")
            if d.get("description"):
                out.append(d["description"].strip() + "\n")
            code = (d.get("mermaid_code", "") or "").strip()
            out.append("```mermaid")
            out.append(code)
            out.append("```\n")

    ai = notes.get("action_items") or []
    if ai:
        out.append("## Action Items\n")
        out.append("| Person | Task | Deadline |")
        out.append("|---|---|---|")
        for a in ai:
            out.append(
                f"| {a.get('person','') or '-'} | {a.get('task','') or '-'} | "
                f"{a.get('deadline') or '-'} |"
            )
        out.append("")

    decisions = notes.get("decisions") or []
    if decisions:
        out.append("## Decisions\n")
        for d in decisions:
            out.append(f"- {d}")
        out.append("")

    oq = notes.get("open_questions") or []
    if oq:
        out.append("## Open Questions\n")
        for q in oq:
            out.append(f"- {q}")
        out.append("")

    gl = notes.get("glossary") or []
    if gl:
        out.append("## Glossary\n")
        for g in gl:
            out.append(f"- **{g.get('term','')}** - {g.get('definition','')}")
        out.append("")

    return "\n".join(out).strip() + "\n"


def _esc(s: object) -> str:
    return _html.escape("" if s is None else str(s))


def render_notes_html_fragment(notes: dict) -> str:
    """HTML fragment for embedding inside the Gradio UI. Mermaid handled by host page."""
    p: list[str] = []
    a = p.append
    title = notes.get("title") or "Notes"
    a(f"<h1>{_esc(title)}</h1>")
    if notes.get("content_type"):
        a(f"<p><em>Content type: {_esc(notes['content_type'])}</em></p>")
    if notes.get("tldr"):
        a("<h2>TL;DR</h2>")
        a(f"<p>{_esc(notes['tldr'])}</p>")

    kc = notes.get("key_concepts") or []
    if kc:
        a("<h2>Key Concepts</h2><div class='cards'>")
        for c in kc:
            imp = _esc(c.get("importance", ""))
            imp_html = f"<span class='imp imp-{imp}'>{imp}</span>" if imp else ""
            a(
                "<div class='card'>"
                f"<div class='card-head'><strong>{_esc(c.get('name',''))}</strong> {imp_html}</div>"
                f"<div class='card-body'>{_esc(c.get('definition',''))}</div>"
                "</div>"
            )
        a("</div>")

    dn = notes.get("detailed_notes") or []
    if dn:
        a("<h2>Detailed Notes</h2>")
        for n in dn:
            ts = n.get("timestamp_start")
            ts_html = ""
            if ts:
                # Best-effort: convert MM:SS -> seconds for clickable seek.
                secs = _ts_to_seconds(ts)
                if secs is not None:
                    ts_html = (
                        f" <a class='ts-link' href='#' data-ts='{secs}'>"
                        f"[{_esc(ts)}]</a>"
                    )
                else:
                    ts_html = f" <code>[{_esc(ts)}]</code>"
            a(f"<h3>{_esc(n.get('topic',''))}{ts_html}</h3>")
            content = (n.get("content", "") or "").strip()
            a(f"<p>{_esc(content).replace(chr(10), '<br>')}</p>")

    diagrams = notes.get("diagrams") or []
    if diagrams:
        a("<h2>Diagrams</h2>")
        for d in diagrams:
            a(f"<h3>{_esc(d.get('title',''))}</h3>")
            if d.get("description"):
                a(f"<p>{_esc(d['description'])}</p>")
            code = (d.get("mermaid_code", "") or "").strip()
            a(f"<div class='mermaid'>{_esc(code)}</div>")

    ai = notes.get("action_items") or []
    if ai:
        a("<h2>Action Items</h2><table><thead><tr><th>Person</th><th>Task</th><th>Deadline</th></tr></thead><tbody>")
        for x in ai:
            a(
                "<tr>"
                f"<td>{_esc(x.get('person') or '-')}</td>"
                f"<td>{_esc(x.get('task') or '-')}</td>"
                f"<td>{_esc(x.get('deadline') or '-')}</td>"
                "</tr>"
            )
        a("</tbody></table>")

    decisions = notes.get("decisions") or []
    if decisions:
        a("<h2>Decisions</h2><ul>")
        for d in decisions:
            a(f"<li>{_esc(d)}</li>")
        a("</ul>")

    oq = notes.get("open_questions") or []
    if oq:
        a("<h2>Open Questions</h2><ul>")
        for q in oq:
            a(f"<li>{_esc(q)}</li>")
        a("</ul>")

    gl = notes.get("glossary") or []
    if gl:
        a("<h2>Glossary</h2><dl>")
        for g in gl:
            a(f"<dt><strong>{_esc(g.get('term',''))}</strong></dt>")
            a(f"<dd>{_esc(g.get('definition',''))}</dd>")
        a("</dl>")

    return "\n".join(p)


def _ts_to_seconds(ts: str) -> int | None:
    if not isinstance(ts, str):
        return None
    parts = ts.split(":")
    try:
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
    except ValueError:
        return None
    return None


_HTML_HEAD = """<!doctype html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#222;line-height:1.55}
h1,h2,h3{line-height:1.2}
table{border-collapse:collapse;margin:1rem 0;width:100%}
th,td{border:1px solid #ccc;padding:0.45rem 0.7rem;text-align:left;vertical-align:top}
code{background:#f5f5f5;padding:1px 4px;border-radius:3px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:0.6rem;margin:0.6rem 0}
.card{border:1px solid #e0e0e0;border-radius:6px;padding:0.7rem;background:#fafafa}
.card-head{margin-bottom:0.3rem}
.imp{font-size:0.75rem;padding:1px 6px;border-radius:10px;margin-left:0.3rem;background:#eee}
.imp-high{background:#fde2e2;color:#a30000}
.imp-medium{background:#fff2cc;color:#8a6d00}
.imp-low{background:#e3f1e3;color:#155f15}
.mermaid{margin:1rem 0;text-align:center}
.ts-link{color:#0a58ca;text-decoration:none}
.ts-link:hover{text-decoration:underline}
</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<script>
document.addEventListener("DOMContentLoaded", function(){
  if (window.mermaid) { mermaid.initialize({startOnLoad:true, theme:"default"}); }
});
</script>
</head><body>
"""

_HTML_FOOT = "</body></html>"


def render_notes_html_document(notes: dict) -> str:
    """Self-contained HTML file with Mermaid CDN. Renders offline only if previously cached."""
    head = _HTML_HEAD.replace("{title}", _esc(notes.get("title") or "Notes"))
    return head + render_notes_html_fragment(notes) + _HTML_FOOT
