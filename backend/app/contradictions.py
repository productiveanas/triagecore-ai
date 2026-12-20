"""Cross-document numeric & polarity contradiction detector with effective-date precedence."""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, asdict

from .corpus import PolicyClause

NUMERIC_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(hours?|days?|minutes?|months?|years?|usd|percent|%)\b",
    re.IGNORECASE,
)

PROHIBITION_PATTERN = re.compile(
    r"\b(strictly prohibited|prohibited|forbidden|must not|never allowed|never|banned|not allowed|not permitted)\b",
    re.IGNORECASE,
)
PERMISSION_PATTERN = re.compile(
    r"\b(permitted|allowed|encouraged|authorized|may use|may back up)\b",
    re.IGNORECASE,
)


@dataclass
class Contradiction:
    topic: str
    conflict_type: str  # numeric_conflict | polarity_conflict
    severity: str  # high | critical
    summary: str
    controlling_clause_id: str
    controlling_doc: str
    controlling_date: str
    controlling_highlight: str
    controlling_text: str
    superseded_clause_id: str
    superseded_doc: str
    superseded_date: str
    superseded_highlight: str
    superseded_text: str

    def to_dict(self) -> dict:
        return asdict(self)


def _extract_numeric(text: str) -> list[tuple[float, str, str]]:
    found = []
    for m in NUMERIC_PATTERN.finditer(text):
        val = float(m.group(1))
        unit = m.group(2).lower().rstrip("s")
        found.append((val, unit, m.group(0)))
    return found


def _extract_polarity(text: str) -> tuple[str | None, str]:
    pro = PROHIBITION_PATTERN.search(text)
    if pro:
        return "prohibit", pro.group(0)
    per = PERMISSION_PATTERN.search(text)
    if per:
        return "permit", per.group(0)
    return None, ""


def detect_contradictions(clauses: list[PolicyClause]) -> list[Contradiction]:
    """Compare retrieved clauses sharing a topic and flag numeric or polarity conflicts."""
    by_topic: dict[str, list[PolicyClause]] = defaultdict(list)
    seen_ids: set[str] = set()
    for c in clauses:
        if c.clause_id not in seen_ids:
            seen_ids.add(c.clause_id)
            by_topic[c.topic].append(c)

    conflicts: list[Contradiction] = []
    for topic, group in by_topic.items():
        if len(group) < 2:
            continue
        # Sort newest effective_date first -> group[0] controls
        ordered = sorted(group, key=lambda c: c.effective_date, reverse=True)
        newer = ordered[0]
        for older in ordered[1:]:
            if newer.clause_id == older.clause_id:
                continue

            # 1. Check polarity contradiction
            p_new, span_new = _extract_polarity(newer.text)
            p_old, span_old = _extract_polarity(older.text)
            if p_new and p_old and p_new != p_old:
                conflicts.append(
                    Contradiction(
                        topic=topic,
                        conflict_type="polarity_conflict",
                        severity="critical",
                        summary=(
                            f"Policy polarity conflict on {topic.replace('_', ' ')}: "
                            f"{newer.doc_id} §{newer.section} ('{span_new}') overrides "
                            f"{older.doc_id} §{older.section} ('{span_old}')."
                        ),
                        controlling_clause_id=newer.clause_id,
                        controlling_doc=f"{newer.doc_id} §{newer.section}",
                        controlling_date=newer.effective_date,
                        controlling_highlight=span_new,
                        controlling_text=newer.text,
                        superseded_clause_id=older.clause_id,
                        superseded_doc=f"{older.doc_id} §{older.section}",
                        superseded_date=older.effective_date,
                        superseded_highlight=span_old,
                        superseded_text=older.text,
                    )
                )
                continue

            # 2. Check numeric threshold contradiction (same unit, different value)
            nums_new = _extract_numeric(newer.text)
            nums_old = _extract_numeric(older.text)
            flagged = False
            for val_n, unit_n, raw_n in nums_new:
                for val_o, unit_o, raw_o in nums_old:
                    if unit_n == unit_o and abs(val_n - val_o) > 1e-6:
                        conflicts.append(
                            Contradiction(
                                topic=topic,
                                conflict_type="numeric_conflict",
                                severity="high",
                                summary=(
                                    f"Numeric threshold conflict on {topic.replace('_', ' ')}: "
                                    f"{newer.doc_id} §{newer.section} mandates '{raw_n}' vs. "
                                    f"{older.doc_id} §{older.section} ('{raw_o}')."
                                ),
                                controlling_clause_id=newer.clause_id,
                                controlling_doc=f"{newer.doc_id} §{newer.section}",
                                controlling_date=newer.effective_date,
                                controlling_highlight=raw_n,
                                controlling_text=newer.text,
                                superseded_clause_id=older.clause_id,
                                superseded_doc=f"{older.doc_id} §{older.section}",
                                superseded_date=older.effective_date,
                                superseded_highlight=raw_o,
                                superseded_text=older.text,
                            )
                        )
                        flagged = True
                        break
                if flagged:
                    break
    return conflicts
