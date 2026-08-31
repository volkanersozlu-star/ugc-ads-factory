import json
import time
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional

BASE_OUTPUT = Path(__file__).parent.parent / "output"


@dataclass
class RunInfo:
    run_id: str
    created_at: float
    character_desc: str
    script_preview: str
    aspect_ratio: str
    status: str
    final_video: Optional[str] = None


def make_run_dir(run_id: str) -> Path:
    d = BASE_OUTPUT / run_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def save_run_meta(run_id: str, meta: dict) -> None:
    path = BASE_OUTPUT / run_id / "meta.json"
    path.write_text(json.dumps(meta, indent=2))


def load_run_meta(run_id: str) -> Optional[dict]:
    path = BASE_OUTPUT / run_id / "meta.json"
    if path.exists():
        return json.loads(path.read_text())
    return None


def list_runs() -> list[RunInfo]:
    if not BASE_OUTPUT.exists():
        return []
    runs = []
    for d in sorted(BASE_OUTPUT.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not d.is_dir():
            continue
        meta = load_run_meta(d.name)
        if meta:
            runs.append(RunInfo(**meta))
    return runs


def generate_run_id() -> str:
    import random, string
    ts = int(time.time())
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
    return f"run_{ts}_{suffix}"
