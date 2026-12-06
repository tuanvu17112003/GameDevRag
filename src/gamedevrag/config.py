from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
import yaml


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    root: Path
    default_unity_version: str
    default_render_pipeline: str
    sqlite_db: Path
    lancedb_dir: Path
    playbooks_dir: Path
    vault_dir: Path
    models_dir: Path
    unity_docs_db: Path
    embedder: str
    reranker: str
    enable_conditional_rerank: bool
    rrf_k: int
    default_top_k: int
    max_child_chars: int
    max_parent_chars: int


def _resolve_path(root: Path, raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (root / p)


def load_settings(root: Path | None = None) -> Settings:
    base = (root or repo_root()).resolve()
    cfg_path = base / "config" / "settings.yaml"
    data: dict = {}
    if cfg_path.exists():
        data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}

    project = data.get("project", {})
    paths = data.get("paths", {})
    retrieval = data.get("retrieval", {})

    return Settings(
        root=base,
        default_unity_version=os.environ.get(
            "GAMEDEV_UNITY_VERSION", str(project.get("default_unity_version", "6000.3"))
        ),
        default_render_pipeline=str(project.get("default_render_pipeline", "URP")),
        sqlite_db=_resolve_path(
            base, os.environ.get("GAMEDEV_SQLITE_DB", paths.get("sqlite_db", "data/gamedev.sqlite3"))
        ),
        lancedb_dir=_resolve_path(
            base, os.environ.get("GAMEDEV_LANCEDB_DIR", paths.get("lancedb_dir", "data/lancedb"))
        ),
        playbooks_dir=_resolve_path(
            base, os.environ.get("GAMEDEV_PLAYBOOKS_DIR", paths.get("playbooks_dir", "playbooks"))
        ),
        vault_dir=_resolve_path(
            base, os.environ.get("GAMEDEV_VAULT_DIR", paths.get("vault_dir", "data/vault"))
        ),
        models_dir=_resolve_path(
            base, os.environ.get("GAMEDEV_MODELS_DIR", paths.get("models_dir", "models"))
        ),
        unity_docs_db=_resolve_path(
            base,
            os.environ.get(
                "GAMEDEV_UNITY_DOCS_DB",
                paths.get("unity_docs_db", "H:/TestAI/UnityDocs/data/unity.sqlite3"),
            ),
        ),
        embedder=os.environ.get("GAMEDEV_EMBEDDER", str(retrieval.get("embedder", "bge-m3-onnx"))),
        reranker=os.environ.get("GAMEDEV_RERANKER", str(retrieval.get("reranker", "bge-reranker-base-onnx"))),
        enable_conditional_rerank=bool(retrieval.get("enable_conditional_rerank", False)),
        rrf_k=int(retrieval.get("rrf_k", 60)),
        default_top_k=int(retrieval.get("default_top_k", 5)),
        max_child_chars=int(retrieval.get("max_child_chars", 1100)),
        max_parent_chars=int(retrieval.get("max_parent_chars", 4500)),
    )


def load_taxonomy(root: Path | None = None) -> list[dict]:
    base = (root or repo_root()).resolve()
    tax_path = base / "config" / "taxonomy.yaml"
    if not tax_path.exists():
        return []
    data = yaml.safe_load(tax_path.read_text(encoding="utf-8")) or {}
    return list(data.get("domains", []))
