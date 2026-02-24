from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml


def get_repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_config(path: Optional[str] = None) -> dict:
    root = get_repo_root()
    cfg_path = Path(path) if path else root / "configs" / "default.yaml"
    with cfg_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve_path(root: Path, rel: str) -> Path:
    rel_path = Path(rel)
    return rel_path if rel_path.is_absolute() else root / rel_path
