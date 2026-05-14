"""Backend config + sys.path bootstrap so we can import project-root modules."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RUNS_DIR = ROOT / "runs"
DEFAULT_EMBED_MODEL = "all-MiniLM-L6-v2"
DEFAULT_WHISPER_MODEL = "small"
