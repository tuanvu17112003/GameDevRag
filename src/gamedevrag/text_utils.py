from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Any

import yaml

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_SYMBOL_RE = re.compile(
    r"\b(?:[A-Z][A-Za-z0-9_]*(?:2D|3D|SO|UI|HUD)?(?:\.[A-Za-z_][A-Za-z0-9_]*)*|"
    r"[a-z_][A-Za-z0-9_]*\.[A-Z][A-Za-z0-9_]*)\b"
)
_GENERIC_WORDS = {
    "The", "This", "That", "When", "What", "Why", "How", "With", "From", "Into",
    "Unity", "Note", "Pitfall", "Pattern", "Fix", "Root", "Cause", "Symptom",
    "False", "True", "Null", "None", "Layer", "Tier", "Phase", "Step", "Check",
}
_UPPER_NOISE = {
    "AND", "OR", "NOT", "NEAR", "XOR", "FOR", "THE", "ARE", "BUT", "ALL",
    "ANY", "CAN", "DID", "DOES", "HAS", "HAD", "HOW", "WHY", "WHO", "USE",
    "SET", "GET", "ADD", "NEW", "OLD", "ONE", "TWO", "OUT", "OFF", "END",
    "YES", "YET", "YOU", "OUR", "ITS", "WAS", "SEE", "TRY", "MAX", "MIN",
}


def strip_diacritics(text: str) -> str:
    """Convert Vietnamese accented text into lowercase ASCII for matching."""
    decomposed = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def slugify(value: str, max_len: int = 80) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", strip_diacritics(value)).strip("-")
    return s[:max_len] or "item"


def content_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_code_symbols(text: str, max_symbols: int = 32) -> list[str]:
    """Extract likely C#/Unity API symbols (PascalCase or dotted identifiers) for FTS5."""
    seen: dict[str, None] = {}
    for m in _SYMBOL_RE.finditer(text):
        sym = m.group(0)
        if sym in _GENERIC_WORDS or sym in _UPPER_NOISE or len(sym) < 3:
            continue
        if "." not in sym and "_" not in sym and not any(c.isupper() for c in sym[1:]) and not sym.endswith(("2D", "3D")):
            # Skip plain single capitalized English words like "Player" unless dotted, underscored, or multi-hump
            if sym not in {"Animator", "Tilemap", "Collider", "Sprite", "Shader", "Audio", "Canvas", "Prefab"}:
                continue
        seen[sym] = None
        if len(seen) >= max_symbols:
            break
    return list(seen.keys())


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter safely; returns (metadata_dict, body_markdown)."""
    normalized = text.lstrip("\ufeff")
    if not normalized.startswith("---"):
        return {}, normalized
    lines = normalized.splitlines()
    end_idx: int | None = None
    for idx in range(1, min(len(lines), 120)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}, normalized
    yaml_src = "\n".join(lines[1:end_idx])
    try:
        meta = yaml.safe_load(yaml_src) or {}
    except yaml.YAMLError:
        # Fallback for legacy docs with unquoted colons in title/notes
        meta = {}
        cur_key: str | None = None
        for raw_ln in lines[1:end_idx]:
            if raw_ln.strip().startswith("- ") and cur_key:
                meta.setdefault(cur_key, [])
                if isinstance(meta[cur_key], list):
                    meta[cur_key].append(raw_ln.strip()[2:].strip())
            elif ":" in raw_ln and not raw_ln.startswith((" ", "\t")):
                k, v = raw_ln.split(":", 1)
                cur_key = k.strip()
                val = v.strip().strip('"').strip("'")
                meta[cur_key] = [] if val == "" else val
    if not isinstance(meta, dict):
        meta = {}
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")
    return meta, body


def collapse_table_padding(text: str) -> str:
    """Collapse excessive column padding spaces in Markdown tables outside code fences."""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append(line)
        elif not in_fence and line.lstrip().startswith("|"):
            out.append(re.sub(r" {2,}", " ", line))
        else:
            out.append(line)
    return "\n".join(out)


def split_markdown_sections(body: str) -> list[tuple[int, str, str]]:
    """Split markdown into (level, heading, content) tuples while ignoring headings inside fences."""
    sections: list[tuple[int, str, str]] = []
    cur_level = 1
    cur_heading = ""
    buf: list[str] = []
    in_fence = False

    for line in body.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            buf.append(line)
            continue
        if not in_fence:
            m = _HEADING_RE.match(line)
            if m:
                content = "\n".join(buf).strip()
                if content or cur_heading:
                    sections.append((cur_level, cur_heading, content))
                cur_level = len(m.group(1))
                cur_heading = m.group(2).strip()
                buf = []
                continue
        buf.append(line)

    tail = "\n".join(buf).strip()
    if tail or cur_heading:
        sections.append((cur_level, cur_heading, tail))
    return sections


def _normalize_inline_fences(text: str) -> list[str]:
    """Break prose lines outside code blocks that embed an odd inline ``` fence marker."""
    out: list[str] = []
    in_fence = False
    for raw_line in text.splitlines():
        stripped = raw_line.lstrip()
        if in_fence:
            out.append(raw_line)
            if stripped.startswith("```"):
                in_fence = False
            continue
        if stripped.startswith("```"):
            out.append(raw_line)
            if stripped.count("```") % 2 == 1:
                in_fence = True
            continue
        if raw_line.count("```") % 2 == 1:
            idx = raw_line.rfind("```")
            before = raw_line[:idx].rstrip()
            after = raw_line[idx:]
            if before:
                out.append(before)
            out.append(after)
            in_fence = True
        else:
            out.append(raw_line)
    return out


def _split_atomic_blocks(text: str) -> list[tuple[str, str]]:
    """Tokenize markdown section text into ('fence'|'table'|'para', text) atomic blocks."""
    lines = _normalize_inline_fences(text)
    blocks: list[tuple[str, str]] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.lstrip()

        if stripped.startswith("```"):
            if stripped.count("```") >= 2 and stripped.count("```") % 2 == 0:
                blocks.append(("fence", line))
                i += 1
                continue
            fence_lines = [line]
            closed = False
            i += 1
            while i < n:
                fence_lines.append(lines[i])
                if lines[i].lstrip().startswith("```"):
                    closed = True
                    i += 1
                    break
                i += 1
            if not closed:
                fence_lines.append("```")
            blocks.append(("fence", "\n".join(fence_lines)))
            continue

        if stripped.startswith("|"):
            table_lines = [line]
            i += 1
            while i < n and lines[i].lstrip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            blocks.append(("table", "\n".join(table_lines)))
            continue

        if not stripped:
            i += 1
            continue

        para_lines = [line]
        i += 1
        while i < n:
            nxt = lines[i].lstrip()
            if not nxt or nxt.startswith("```") or nxt.startswith("|"):
                break
            para_lines.append(lines[i])
            i += 1
        blocks.append(("para", "\n".join(para_lines)))

    return blocks


def _split_long_table(table_text: str, max_chars: int) -> list[str]:
    lines = table_text.splitlines()
    if len(lines) >= 2 and len(lines[1].strip()) < 500 and re.fullmatch(r"\|?[\s:\-\|]+", lines[1].strip()):
        header = "\n".join(lines[:2]) + "\n"
        rows = lines[2:]
    else:
        header = ""
        rows = lines

    chunks: list[str] = []
    buf = ""
    for row in rows:
        candidate = f"{buf}\n{row}" if buf else row
        if buf and len(header) + len(candidate) > max_chars:
            chunks.append((header + buf).strip())
            buf = row
        else:
            buf = candidate
    if buf:
        chunks.append((header + buf).strip())
    return chunks


def _split_long_text(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text.strip()] if text.strip() else []
    parts: list[str] = []
    cur = text.strip()
    while len(cur) > max_chars:
        cut = cur.rfind("\n", 0, max_chars)
        if cut < max_chars // 3:
            cut = cur.rfind(" ", 0, max_chars)
        if cut <= 0:
            cut = max_chars
        parts.append(cur[:cut].strip())
        cur = cur[cut:].lstrip()
    if cur:
        parts.append(cur)
    return parts


def split_preserving_code(text: str, max_chars: int = 1100) -> list[str]:
    """Split markdown text into chunks without ever breaking inside code fences or splitting table headers."""
    cleaned = collapse_table_padding(text).strip()
    if not cleaned:
        return []
    blocks = _split_atomic_blocks(cleaned)
    expanded: list[tuple[str, str]] = []
    for kind, content in blocks:
        if kind == "table" and len(content) > max_chars:
            for part in _split_long_table(content, max_chars):
                expanded.append(("table", part))
        elif kind == "para" and len(content) > max_chars:
            for part in _split_long_text(content, max_chars):
                expanded.append(("para", part))
        else:
            # Keep fenced code blocks intact up to a generous hard ceiling (2.2x max_chars)
            if kind == "fence" and len(content) > int(max_chars * 2.2):
                lines = content.splitlines()
                lang_fence = lines[0]
                inner = "\n".join(lines[1:-1]) if len(lines) >= 2 and lines[-1].lstrip().startswith("```") else "\n".join(lines[1:])
                for sub in _split_long_text(inner, max_chars - 16):
                    expanded.append(("fence", f"{lang_fence}\n{sub}\n```"))
            else:
                expanded.append((kind, content))

    chunks: list[str] = []
    buf = ""
    for _kind, block in expanded:
        candidate = f"{buf}\n\n{block}" if buf else block
        if buf and len(candidate) > max_chars:
            chunks.append(buf.strip())
            buf = block
        else:
            buf = candidate
    if buf:
        chunks.append(buf.strip())
    return chunks
