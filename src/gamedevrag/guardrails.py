from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import repo_root
from .models import GuardrailIssue


@dataclass(frozen=True)
class GuardrailRule:
    rule_id: str
    severity: str
    unity_min_version: str
    pattern: re.Pattern[str]
    message: str
    replacement: str


class GuardrailValidator:
    """Scans C#/Markdown knowledge against Unity 6000.3 deprecations & anti-patterns."""

    def __init__(self, config_path: Path | None = None):
        path = config_path or (repo_root() / "config" / "guardrails.yaml")
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        self.warning_markers = tuple(m.lower() for m in data.get("warning_context_markers", []))
        self.rules: list[GuardrailRule] = [
            GuardrailRule(
                rule_id=r["id"],
                severity=r.get("severity", "warning"),
                unity_min_version=str(r.get("unity_min_version", "6000.0")),
                pattern=re.compile(r["pattern"]),
                message=r["message"],
                replacement=r["replacement"],
            )
            for r in data.get("rules", [])
        ]

    def _is_warning_line(self, line: str, in_fence: bool, in_pitfall_section: bool) -> bool:
        low = line.lower()
        if in_fence:
            # Inside code blocks, only explicit bad-example annotations count as intentional warnings
            return any(marker in low for marker in ("// bad", "// legacy", "// deprecated", "// avoid", "// wrong", "// không dùng"))
        if in_pitfall_section:
            return True
        return any(marker in low for marker in self.warning_markers)

    def scan_text(self, text: str, *, respect_warning_context: bool = True) -> list[GuardrailIssue]:
        issues: list[GuardrailIssue] = []
        in_fence = False
        in_pitfall_section = False

        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                continue
            if not in_fence and stripped.startswith("#"):
                h_low = stripped.lower()
                in_pitfall_section = any(
                    k in h_low for k in ("pitfall", "anti-pattern", "cạm bẫy", "lỗi thường gặp", "tránh")
                )

            if respect_warning_context and self._is_warning_line(line, in_fence, in_pitfall_section):
                continue

            for rule in self.rules:
                m = rule.pattern.search(line)
                if m:
                    issues.append(
                        GuardrailIssue(
                            rule_id=rule.rule_id,
                            severity=rule.severity,
                            line_no=idx,
                            snippet=stripped[:140],
                            message=rule.message,
                            replacement=rule.replacement,
                        )
                    )
        return issues

    @staticmethod
    def evaluate_status(
        issues: list[GuardrailIssue],
        *,
        strict_playbook: bool = False,
    ) -> tuple[str, list[str]]:
        if not issues:
            return "approved", []

        warnings = list(
            dict.fromkeys(f"[{i.rule_id}] {i.message} -> {i.replacement}" for i in issues)
        )
        has_error = any(i.severity == "error" for i in issues)
        if strict_playbook and has_error:
            return "quarantined", warnings
        return "deprecated_warn", warnings
