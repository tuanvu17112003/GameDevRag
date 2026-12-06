from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterator

from ..models import PitfallRecord
from ..text_utils import parse_frontmatter, slugify

_EXCLUDED_DIR_PARTS = {
    "library", "temp", "obj", "logs", ".git", ".vs", ".idea", "node_modules", "__pycache__", "builds", "userSettings",
}
_CODE_EXTS = {".cs", ".shader", ".hlsl", ".cginc", ".lua", ".md", ".txt"}


def iter_clean_repo_files(repo_dir: Path, *, max_file_bytes: int = 180_000) -> Iterator[Path]:
    """Yield code/doc files from a cloned repo while strictly skipping Unity Library/Temp/.git bloat."""
    if not repo_dir.is_dir():
        return
    for path in sorted(repo_dir.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = {p.lower() for p in path.relative_to(repo_dir).parts[:-1]}
        if rel_parts & _EXCLUDED_DIR_PARTS:
            continue
        if path.suffix.lower() not in _CODE_EXTS:
            continue
        if path.name.lower() in {"license", "license.md", "code-of-conduct.md", "contributing.md"}:
            continue
        if path.stat().st_size == 0 or path.stat().st_size > max_file_bytes:
            continue
        yield path


def parse_youtube_json_file(path: Path) -> tuple[str, str, str, str, str]:
    """Parse transcript JSON saved by GameDocs/UnityLessonDocs/PixelDrawDocs."""
    data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    title = str(data.get("title") or path.stem)
    url = str(data.get("webpage_url") or data.get("url") or "")
    uploader = str(data.get("uploader") or data.get("channel") or "")
    upload_date = str(data.get("upload_date") or "")
    if len(upload_date) == 8 and upload_date.isdigit():
        upload_date = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:]}"

    chapters = data.get("chapters") or []
    transcript = str(data.get("transcript") or data.get("subtitles_text") or "").strip()
    if not transcript and isinstance(data.get("segments"), list):
        transcript = "\n".join(str(s.get("text", "")).strip() for s in data["segments"] if s.get("text"))
    description = str(data.get("description") or "").strip()

    parts: list[str] = []
    if chapters:
        chap_lines = [
            f"- [{int(c.get('start_time', 0)) // 60:02d}:{int(c.get('start_time', 0)) % 60:02d}] {c.get('title', '')}"
            for c in chapters
            if c.get("title")
        ]
        if chap_lines:
            parts.append("## Video Chapters\n" + "\n".join(chap_lines))
    if transcript:
        parts.append("## Transcript\n" + transcript)
    elif description:
        parts.append("## Description\n" + description)
    return title, url, uploader, upload_date, "\n\n".join(parts).strip()


def extract_pitfall_rows_from_curated_md(
    doc_id: str,
    domain: str,
    unity_version: str,
    source_url: str,
    markdown_text: str,
) -> list[PitfallRecord]:
    """Extract numbered pitfall table rows from legacy curated `09_`/`10_` pitfall catalogs."""
    _meta, body = parse_frontmatter(markdown_text)
    records: list[PitfallRecord] = []
    counter = 0
    for line in body.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 4:
            continue
        if not cells[0].isdigit():
            continue
        symptom, root_cause, fix = cells[1], cells[2], cells[3]
        if not symptom or not fix:
            continue
        counter += 1
        records.append(
            PitfallRecord(
                pitfall_id=f"{doc_id}_pf_{counter:03d}",
                doc_id=doc_id,
                domain=domain,
                unity_version=unity_version,
                symptom=symptom,
                root_cause=root_cause,
                fix=fix,
                severity="high",
                source_url=source_url,
            )
        )
    return records


def infer_legacy_unity_version(path_or_name: str, text: str, default: str = "agnostic") -> str:
    low_name = path_or_name.lower()
    if any(k in low_name for k in ("6000.3", "unity63")):
        return "6000.3"
    if any(k in low_name for k in ("6000.0", "unity6", "happy_harvest", "rendergraph")):
        return "6000.0"
    if any(k in low_name for k in ("brackeys", "mistertaft", "sunnyvalley", "navmeshplus", "2022")):
        return "2022.3"
    if re.search(r"\b(?:rb\.velocity|FindObjectOfType|CinemachineVirtualCamera)\b", text):
        return "2022.3"
    if re.search(r"\b(?:linearVelocity|linearDamping|CinemachinePositionComposer|FindFirstObjectByType)\b", text):
        return "6000.0"
    return default


def safe_doc_id(prefix: str, name: str) -> str:
    slug = slugify(name, max_len=52)
    if len(name) > 48:
        import hashlib
        short = hashlib.sha1(name.encode("utf-8", errors="ignore")).hexdigest()[:6]
        return f"{prefix}_{slug}_{short}"
    return f"{prefix}_{slug}"
