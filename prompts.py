"""LLM prompts. Kept flat and string-y so they're easy to iterate on."""

SUMMARY_CHUNK_PROMPT = (
    "You are given a transcript from a meeting, along with some optional context.\n\n"
    "Context: {context}\n\n"
    "The transcript is as follows:\n\n"
    "{text}\n\n"
    "Please summarize the transcript."
)

MERGE_SUMMARIES_PROMPT = (
    "You are given several partial summaries of consecutive sections of a single "
    "transcript, along with optional context. Merge them into one coherent, "
    "non-repetitive summary that preserves the important details and chronology.\n\n"
    "Context: {context}\n\n"
    "{joined}\n\n"
    "Write the merged summary now."
)

STRUCTURED_NOTES_SYSTEM = """You are a meticulous note-taker that converts transcripts into structured JSON notes.

Output ONLY a single valid JSON object - no prose, no code fences, no commentary before or after.

Schema (every key required, but arrays may be empty):
{
  "content_type": "meeting" | "lecture" | "podcast" | "other",
  "title": "string",
  "tldr": "2-3 sentences",
  "key_concepts": [{"name": "string", "definition": "1 sentence", "importance": "high|medium|low"}],
  "detailed_notes": [{"topic": "string", "content": "markdown string", "timestamp_start": "MM:SS or null"}],
  "action_items": [{"person": "string", "task": "string", "deadline": "string or null"}],
  "decisions": ["string"],
  "open_questions": ["string"],
  "diagrams": [{"title": "string", "description": "string", "mermaid_code": "string", "related_topic": "string"}],
  "glossary": [{"term": "string", "definition": "string"}]
}

Rules:
- Adapt to content_type. Meetings emphasize action_items, decisions, open_questions. Lectures emphasize key_concepts, glossary, detailed_notes. Empty arrays for irrelevant fields.
- Diagrams: ONLY for genuinely structural concepts (multi-step processes, hierarchies, sequences, relationships, timelines). DO NOT generate diagrams for simple definitions or single facts. Aim for 1-4 diagrams TOTAL across the whole document - quality over quantity. Zero diagrams is fine.
- Mermaid syntax: flowchart TD/LR for processes, sequenceDiagram for interactions, mindmap for concept clusters, timeline for chronologies. mermaid_code must be valid Mermaid (no surrounding fences).
- Timestamps: if transcript lines are prefixed with [MM:SS], copy the relevant timestamp into timestamp_start. Otherwise null.
- Do not invent facts not in the transcript.
"""

EXAMPLE_MEETING_INPUT = """[00:00] Alice: Quick standup. Bob, where are we on the migration?
[00:08] Bob: Auth service is moved over, sessions next week.
[00:15] Alice: OK. We decided last sync to drop the legacy adapter. Confirming - everyone good?
[00:24] Carol: Yep, fine by me.
[00:27] Alice: Carol, can you draft the deprecation notice by Friday?
[00:33] Carol: Will do.
[00:35] Alice: Bob, follow up with infra about the rate limit issue we hit yesterday."""

EXAMPLE_MEETING_OUTPUT = """{
  "content_type": "meeting",
  "title": "Auth Migration Standup",
  "tldr": "Auth service migration is on track with sessions migrating next week. The team confirmed dropping the legacy adapter and assigned a deprecation notice and an infra follow-up.",
  "key_concepts": [],
  "detailed_notes": [
    {"topic": "Migration progress", "content": "Auth service has been migrated. Session migration is scheduled for next week.", "timestamp_start": "00:08"},
    {"topic": "Legacy adapter decision", "content": "Team confirmed the prior decision to drop the legacy adapter; no objections.", "timestamp_start": "00:15"}
  ],
  "action_items": [
    {"person": "Carol", "task": "Draft deprecation notice for the legacy adapter", "deadline": "Friday"},
    {"person": "Bob", "task": "Follow up with infra about yesterday's rate limit issue", "deadline": null}
  ],
  "decisions": ["Drop the legacy auth adapter (confirmed)."],
  "open_questions": [],
  "diagrams": [
    {
      "title": "Auth migration sequence",
      "description": "Order of services being migrated.",
      "mermaid_code": "flowchart LR\\n    A[Auth service - DONE] --> B[Sessions - next week] --> C[Legacy adapter - deprecated]",
      "related_topic": "Migration progress"
    }
  ],
  "glossary": []
}"""

EXAMPLE_LECTURE_INPUT = """[00:00] Today we cover the TCP three-way handshake.
[00:05] The client sends a SYN packet to the server.
[00:11] Server replies with SYN-ACK.
[00:15] Client responds with ACK and the connection is established.
[00:22] This handshake establishes initial sequence numbers and confirms both directions are reachable.
[00:31] A SYN flood attack abuses this by sending many SYNs without completing the ACK, exhausting the server's half-open connection table."""

EXAMPLE_LECTURE_OUTPUT = """{
  "content_type": "lecture",
  "title": "TCP Three-Way Handshake",
  "tldr": "The TCP three-way handshake (SYN, SYN-ACK, ACK) establishes a connection and synchronizes sequence numbers. SYN flood attacks exploit it by leaving handshakes incomplete.",
  "key_concepts": [
    {"name": "Three-way handshake", "definition": "A TCP connection establishment procedure exchanging SYN, SYN-ACK, and ACK packets.", "importance": "high"},
    {"name": "SYN flood attack", "definition": "A denial-of-service attack that sends many SYN packets without completing the handshake.", "importance": "medium"}
  ],
  "detailed_notes": [
    {"topic": "Handshake steps", "content": "1. Client to Server: SYN. 2. Server to Client: SYN-ACK. 3. Client to Server: ACK. After step 3 the connection is established.", "timestamp_start": "00:05"},
    {"topic": "Purpose", "content": "Synchronizes initial sequence numbers and confirms bidirectional reachability.", "timestamp_start": "00:22"},
    {"topic": "Attack vector", "content": "SYN floods exhaust the server's half-open connection table by never sending the final ACK.", "timestamp_start": "00:31"}
  ],
  "action_items": [],
  "decisions": [],
  "open_questions": [],
  "diagrams": [
    {
      "title": "TCP three-way handshake",
      "description": "Packet exchange between client and server.",
      "mermaid_code": "sequenceDiagram\\n    participant C as Client\\n    participant S as Server\\n    C->>S: SYN\\n    S->>C: SYN-ACK\\n    C->>S: ACK\\n    Note over C,S: Connection established",
      "related_topic": "Handshake steps"
    }
  ],
  "glossary": [
    {"term": "SYN", "definition": "TCP flag initiating a connection."},
    {"term": "SYN-ACK", "definition": "Acknowledgement of a SYN combined with the server's own SYN."},
    {"term": "ACK", "definition": "Acknowledgement packet."}
  ]
}"""


def build_structured_notes_prompt(transcript_with_ts: str, retry_feedback: str = "") -> str:
    parts = [
        STRUCTURED_NOTES_SYSTEM,
        "\n\n--- Example 1: meeting ---\nInput transcript:\n", EXAMPLE_MEETING_INPUT,
        "\nExpected JSON output:\n", EXAMPLE_MEETING_OUTPUT,
        "\n\n--- Example 2: lecture ---\nInput transcript:\n", EXAMPLE_LECTURE_INPUT,
        "\nExpected JSON output:\n", EXAMPLE_LECTURE_OUTPUT,
        "\n\n--- Now process this transcript ---\nInput transcript:\n",
        transcript_with_ts,
    ]
    if retry_feedback:
        parts.append(
            "\n\nYour previous attempt was invalid: " + retry_feedback
            + "\nReturn ONLY a single valid JSON object matching the schema. No prose, no fences."
        )
    parts.append("\nJSON output:\n")
    return "".join(parts)


STRUCTURED_NOTES_API_SYSTEM = """You convert transcripts (meetings, lectures, podcasts) into structured JSON notes.

Output ONLY a single valid JSON object. No prose, no code fences, no commentary before or after.

Schema (every key required; arrays may be empty):
{
  "content_type": "meeting" | "lecture" | "podcast" | "other",
  "title": "string",
  "tldr": "2-3 sentences",
  "key_concepts": [{"name": "string", "definition": "1 sentence", "importance": "high|medium|low"}],
  "detailed_notes": [{"topic": "string", "content": "markdown string", "timestamp_start": "MM:SS or null"}],
  "action_items": [{"person": "string", "task": "string", "deadline": "string or null"}],
  "decisions": ["string"],
  "open_questions": ["string"],
  "diagrams": [{"title": "string", "description": "string", "mermaid_code": "string", "related_topic": "string"}],
  "glossary": [{"term": "string", "definition": "string"}]
}

Rules:
- Adapt to content_type. Meetings emphasize action_items/decisions/open_questions. Lectures emphasize key_concepts/glossary/detailed_notes. Use empty arrays for irrelevant fields.
- Diagrams ONLY for genuinely structural concepts (multi-step processes, hierarchies, sequences, relationships, timelines). Aim for 1-4 diagrams total. Zero is fine.
- Mermaid: flowchart TD/LR, sequenceDiagram, mindmap, or timeline. mermaid_code must be valid Mermaid (no surrounding fences). Escape newlines as \\n inside the JSON string.
- Timestamps: copy [MM:SS] markers from the transcript into timestamp_start when relevant; otherwise null.
- Do not invent facts not in the transcript.
"""


def build_structured_notes_api_prompt(transcript_with_ts: str, retry_feedback: str = "") -> str:
    parts = ["Transcript:\n\n", transcript_with_ts]
    if retry_feedback:
        parts.append(
            "\n\nYour previous attempt was invalid: " + retry_feedback
            + "\nReturn ONLY a single valid JSON object matching the schema."
        )
    return "".join(parts)


RAG_PROMPT = (
    "Answer the user's question using ONLY the context below. Cite timestamps in [MM:SS] "
    "format whenever you draw from a context chunk. If the answer isn't in the context, "
    "say so plainly.\n\n"
    "Context:\n{context}\n\n"
    "Question: {question}\n\n"
    "Answer:"
)

RAG_GLOBAL_PROMPT = (
    "Answer the user's question using ONLY the context below. Each chunk is labeled with "
    "its source run and timestamp. Cite the source as [<run>: MM:SS] whenever you use a "
    "chunk. If the answer isn't in the context, say so plainly.\n\n"
    "Context:\n{context}\n\n"
    "Question: {question}\n\n"
    "Answer:"
)
