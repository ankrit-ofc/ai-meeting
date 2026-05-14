"""RAG layer: one persistent Chroma collection, run_id-filtered queries."""
from __future__ import annotations

from pathlib import Path

CHROMA_DIR = Path(__file__).parent / "runs" / ".chroma"
COLLECTION_NAME = "meeting_chunks"
DEFAULT_EMBED_MODEL = "all-MiniLM-L6-v2"

_client = None
_collection = None
_embed_fn = None
_embed_model_name = None


def _ensure(embed_model: str = DEFAULT_EMBED_MODEL):
    global _client, _collection, _embed_fn, _embed_model_name
    import chromadb
    from chromadb.utils import embedding_functions

    if _client is None:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        _client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    if _embed_fn is None or _embed_model_name != embed_model:
        _embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=embed_model
        )
        _embed_model_name = embed_model
        _collection = None
    if _collection is None:
        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME, embedding_function=_embed_fn
        )
    return _collection


def index_run(
    run_id: str,
    source_name: str,
    chunks: list[dict],
    embed_model: str = DEFAULT_EMBED_MODEL,
) -> int:
    if not chunks:
        return 0
    coll = _ensure(embed_model)
    try:
        coll.delete(where={"run_id": run_id})
    except Exception:
        pass
    ids = [f"{run_id}__{i}" for i in range(len(chunks))]
    docs = [c["text"] for c in chunks]
    metas = [
        {
            "run_id": run_id,
            "source_name": source_name,
            "timestamp_start": float(c["timestamp_start"]),
            "timestamp_end": float(c["timestamp_end"]),
        }
        for c in chunks
    ]
    coll.add(ids=ids, documents=docs, metadatas=metas)
    return len(chunks)


def query(
    question: str,
    run_id: str | None = None,
    k: int = 5,
    embed_model: str = DEFAULT_EMBED_MODEL,
) -> list[dict]:
    coll = _ensure(embed_model)
    where = {"run_id": run_id} if run_id else None
    res = coll.query(query_texts=[question], n_results=k, where=where)
    docs = (res.get("documents") or [[]])[0]
    metas = (res.get("metadatas") or [[]])[0]
    out: list[dict] = []
    for doc, meta in zip(docs, metas):
        item = {"text": doc}
        item.update(meta or {})
        out.append(item)
    return out


def delete_run(run_id: str) -> None:
    try:
        coll = _ensure()
        coll.delete(where={"run_id": run_id})
    except Exception:
        pass


def fmt_ts(seconds: float) -> str:
    s = int(round(float(seconds)))
    return f"{s // 60:02d}:{s % 60:02d}"


def format_context(chunks: list[dict], include_run: bool = False) -> str:
    lines: list[str] = []
    for c in chunks:
        ts = fmt_ts(c.get("timestamp_start", 0.0))
        if include_run:
            run = c.get("run_id", "?")
            lines.append(f"[{run}: {ts}] {c['text']}")
        else:
            lines.append(f"[{ts}] {c['text']}")
    return "\n\n".join(lines)
