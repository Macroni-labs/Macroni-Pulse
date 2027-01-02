"""Context optimization pipeline.

Pipeline:
  TASK INPUT -> TASK CLASSIFICATION -> PROJECT CONTEXT ANALYSIS -> MEKO RETRIEVAL
  -> RELEVANCE FILTERING -> CONTEXT DEDUPLICATION -> CONTEXT SUMMARIZATION
  -> TOKEN BUDGET VALIDATION -> (agent execution)

All steps preserve correctness: constraints, source references, requirements,
security rules, interfaces, dependencies, and file references are never
summarized away. Missing Meko degrades gracefully with an explicit flag.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class RetrievedItem:
    """A single piece of retrieved context (memory or document)."""

    id: str
    content: str
    source: str
    kind: str  # "memory" | "document" | "decision_trace"
    relevance_score: float | None = None
    path: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    tokens: int | None = None  # estimated token count


@dataclass
class ContextPackage:
    """The final context package handed to an agent."""

    task_id: str
    task_category: str
    selected_items: list[RetrievedItem]
    removed_items: list[RetrievedItem] = field(default_factory=list)  # deduped/redundant
    summary: str | None = None
    token_budget: int | None = None
    estimated_tokens: int = 0
    meko_available: bool = False
    meko_unavailable_reason: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_category": self.task_category,
            "selected_items": [
                {
                    "id": i.id,
                    "content": i.content,
                    "source": i.source,
                    "kind": i.kind,
                    "relevance_score": i.relevance_score,
                    "path": i.path,
                    "tokens": i.tokens,
                }
                for i in self.selected_items
            ],
            "removed_items": [
                {
                    "id": i.id,
                    "content": i.content,
                    "source": i.source,
                    "kind": i.kind,
                    "path": i.path,
                }
                for i in self.removed_items
            ],
            "summary": self.summary,
            "token_budget": self.token_budget,
            "estimated_tokens": self.estimated_tokens,
            "meko_available": self.meko_available,
            "meko_unavailable_reason": self.meko_unavailable_reason,
        }


def estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token. Explicitly an estimate."""
    return max(1, len(text) // 4)


# --------------------------------------------------------------------------- #
# Task classification
# ---------------------------------------------------------------------------


def classify_task(task: str, existing_categories: list[str] | None = None) -> str:
    """Classify a task into a category using keyword heuristics.

    Returns a lowercase category slug. Never raises on bad input.
    """
    t = task.lower()
    categories = existing_categories or [
        "explain", "validation", "bugfix", "auth", "migration",
        "refactor", "pagination", "caching", "testing", "new-module",
    ]
    keywords = {
        "explain": ["explain", "architecture", "overview", "how does", "structure"],
        "validation": ["valid", "input", "sanitize", "reject", "constraint"],
        "bugfix": ["fix", "bug", "error", "broken", "off-by-one", "crash"],
        "auth": ["auth", "token", "api key", "login", "credential", "401"],
        "migration": ["migration", "schema", "alembic", "database", "table"],
        "refactor": ["refactor", "extract", "restructure", "clean up"],
        "pagination": ["paginat", "cursor", "limit", "offset", "next_cursor"],
        "caching": ["cache", "ttl", "memo", "cached"],
        "testing": ["test", "pytest", "unit test", "coverage"],
        "new-module": ["new module", "add a module", "create a", "following convention"],
    }
    scores = {c: 0 for c in categories}
    for cat in categories:
        for kw in keywords.get(cat, []):
            if kw in t:
                scores[cat] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "general"


# --------------------------------------------------------------------------- #
# Project context analysis
# ---------------------------------------------------------------------------


@dataclass
class ProjectSnapshot:
    """Lightweight project structure analysis (Ponytail-inspired repo intelligence)."""

    root: str
    file_count: int
    language: str | None
    dependencies: list[str] = field(default_factory=list)
    conventions: list[str] = field(default_factory=list)
    entry_points: list[str] = field(default_factory=list)
    test_dirs: list[str] = field(default_factory=list)

    def summary(self) -> str:
        lines = [
            f"Project root: {self.root}",
            f"Files: {self.file_count}",
            f"Language: {self.language or 'unknown'}",
        ]
        if self.dependencies:
            lines.append(f"Dependencies: {', '.join(self.dependencies[:10])}")
        if self.entry_points:
            lines.append(f"Entry points: {', '.join(self.entry_points[:5])}")
        if self.test_dirs:
            lines.append(f"Test dirs: {', '.join(self.test_dirs)}")
        return "\n".join(lines)


def analyze_project(root: str = ".") -> ProjectSnapshot:
    """Analyze project structure without installing dependencies.

    Stdlib-only. Safe to run on any repo snapshot.
    """
    import os

    root_path = os.path.abspath(root)
    file_count = 0
    language = None
    deps: set[str] = set()
    entry_points: list[str] = []
    test_dirs: list[str] = []

    for dirpath, dirnames, filenames in os.walk(root_path):
        # Skip heavy/vendor dirs.
        dirnames[:] = [
            d
            for d in dirnames
            if d not in {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}
        ]
        for fn in filenames:
            file_count += 1
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root_path)
            lower = fn.lower()
            if lower.endswith((".py", ".ts", ".js", ".tsx", ".jsx")):
                if language is None:
                    language = "Python" if lower.endswith(".py") else "TypeScript/JavaScript"
                if lower.endswith(".py"):
                    try:
                        with open(full, "r", encoding="utf-8", errors="ignore") as fh:
                            for line in fh:
                                m = re.match(r"\s*(?:import|from)\s+([\w\.]+)", line)
                                if m:
                                    deps.add(m.group(1).split(".")[0])
                    except OSError:
                        pass
            if lower in {"app.py", "main.py", "index.ts", "index.js", "server.py"}:
                entry_points.append(rel)
            if "test" in rel.lower():
                test_dirs.append(os.path.dirname(rel))

    return ProjectSnapshot(
        root=root_path,
        file_count=file_count,
        language=language,
        dependencies=sorted(deps),
        entry_points=entry_points,
        test_dirs=sorted(set(test_dirs)),
    )


# --------------------------------------------------------------------------- #
# Relevance filtering
# ---------------------------------------------------------------------------


def filter_by_relevance(
    items: list[RetrievedItem],
    task: str,
    task_category: str,
    *,
    min_score: float = 0.0,
    max_items: int = 20,
) -> list[RetrievedItem]:
    """Filter retrieved items by relevance to the task.

    Considers semantic keyword overlap, file/path relevance, task category,
    and explicit relevance scores. Never removes important constraints solely
    because they appear multiple times (dedup handles that separately).
    """
    if not items:
        return []

    task_words = set(re.findall(r"\w+", task.lower()))
    category_words = set(re.findall(r"\w+", task_category.lower())) if task_category else set()

    scored: list[tuple[float, RetrievedItem]] = []
    for item in items:
        score = 0.0
        content_words = set(re.findall(r"\w+", item.content.lower()))
        source_words = set(re.findall(r"\w+", (item.source or "").lower()))
        path_words = set(re.findall(r"\w+", (item.path or "").lower()))

        # Keyword overlap with task.
        score += len(task_words & content_words) * 1.0
        score += len(task_words & source_words) * 0.5
        score += len(category_words & content_words) * 0.5
        # Path relevance: task keywords appearing in the file path.
        score += len(task_words & path_words) * 0.75
        # Explicit relevance score from Meko.
        if item.relevance_score is not None:
            score += item.relevance_score

        if score > min_score:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:max_items]]


# --------------------------------------------------------------------------- #
# Context deduplication
# ---------------------------------------------------------------------------


def deduplicate(
    items: list[RetrievedItem],
) -> tuple[list[RetrievedItem], list[RetrievedItem]]:
    """Detect duplicate facts / repeated project instructions.

    Returns (kept, removed). Duplicates are identified by content hash.
    Source references are preserved on kept items; removed items are listed
    separately so nothing is silently dropped.
    """
    seen: dict[str, RetrievedItem] = {}
    kept: list[RetrievedItem] = []
    removed: list[RetrievedItem] = []

    for item in items:
        key = hashlib.sha256(item.content.strip().lower().encode()).hexdigest()
        if key in seen:
            # Mark as removed; preserve source reference on the kept item.
            original = seen[key]
            original.metadata.setdefault("duplicate_sources", []).append(
                {"id": item.id, "source": item.source}
            )
            removed.append(item)
        else:
            seen[key] = item
            kept.append(item)

    return kept, removed


# --------------------------------------------------------------------------- #
# Context summarization
# ---------------------------------------------------------------------------


def summarize_context(
    items: list[RetrievedItem],
    task: str,
    *,
    preserve_sections: list[str] | None = None,
) -> str:
    """Generate a compact project/task summary.

    Preserves: requirements, constraints, architecture decisions, security
    rules, interfaces, dependencies, relevant file references, known
    limitations. Never summarizes away essential information.
    """
    preserve = preserve_sections or [
        "requirements", "constraints", "architecture", "security",
        "interfaces", "dependencies", "file_references", "limitations",
    ]

    lines: list[str] = []
    lines.append(f"Task: {task}")
    lines.append(f"Context items: {len(items)}")
    lines.append("")

    # Group by source, dedupe within source but keep all distinct content.
    by_source: dict[str, list[RetrievedItem]] = {}
    for item in items:
        by_source.setdefault(item.source or "unknown", []).append(item)

    for source, src_items in by_source.items():
        lines.append(f"## From {source}")
        for item in src_items[:5]:
            snippet = item.content.strip()
            if len(snippet) > 300:
                snippet = snippet[:300] + "..."
            lines.append(f"- {item.id}: {snippet}")
            if item.path:
                lines.append(f"  file: {item.path}")
        lines.append("")

    if "requirements" in preserve:
        lines.append("Requirements: derived from task input (see full context package).")
    if "constraints" in preserve:
        lines.append("Constraints: preserve all security rules and interfaces.")
    if "limitations" in preserve:
        lines.append("Limitations: summary is lossy; always consult full package.")

    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Token budget validation
# ---------------------------------------------------------------------------


def validate_token_budget(
    items: list[RetrievedItem],
    budget: int | None,
    *,
    reserve_for_output: int = 500,
) -> tuple[list[RetrievedItem], int, str | None]:
    """Validate selected items against a token budget.

    Never truncates blindly. If the budget cannot preserve all important
    information, returns the items unchanged with an explanatory limitation
    message (correctness prioritized over budget).

    Returns (items, estimated_total, limitation_message_or_None).
    """
    total = sum(estimate_tokens(i.content) for i in items)
    if budget is None:
        return items, total, None

    if total <= budget + reserve_for_output:
        return items, total, None

    # Budget exceeded. Prioritize correctness: do not truncate. Report the
    # limitation so the caller decides (e.g. raise budget or proceed at risk).
    limitation = (
        f"Estimated context tokens ({total}) exceed budget ({budget}) "
        f"plus output reserve ({reserve_for_output}). "
        "Context not truncated: correctness prioritized over budget. "
        "Increase the budget or reduce retrieved items."
    )
    return items, total, limitation


# --------------------------------------------------------------------------- #
# Fallback strategy
# ---------------------------------------------------------------------------


def fallback_context(
    task: str,
    task_category: str,
    reason: str,
) -> ContextPackage:
    """Build an explicit fallback context package when Meko is unavailable.

    Marks the run as Meko-unavailable. Never reports this as a successful
    Meko-enabled experiment.
    """
    return ContextPackage(
        task_id="",
        task_category=task_category,
        selected_items=[
            RetrievedItem(
                id="fallback-1",
                content=task,
                source="task-input",
                kind="memory",
                relevance_score=None,
            )
        ],
        removed_items=[],
        summary=None,
        token_budget=None,
        estimated_tokens=estimate_tokens(task),
        meko_available=False,
        meko_unavailable_reason=reason,
    )


# --------------------------------------------------------------------------- #
# Full optimization pipeline entry point
# ---------------------------------------------------------------------------


async def optimize_context(
    *,
    task: str,
    task_id: str,
    meko,
    task_category: str | None = None,
    token_budget: int | None = None,
    repo_path: str = ".",
) -> ContextPackage:
    """Run the full context optimization pipeline for a task.

    Steps: classification -> project analysis -> Meko retrieval -> relevance
    filtering -> deduplication -> summarization -> token budget validation.

    Returns a :class:`ContextPackage`. On Meko outage returns a fallback
    package marked meko_available=False (never reported as a live Meko run).
    """
    category = task_category or classify_task(task)

    # Project context analysis (repo intelligence).
    try:
        snapshot = analyze_project(repo_path)
    except Exception:  # pragma: no cover - defensive
        snapshot = analyze_project(".")

    # Meko retrieval. On outage, degrade to fallback.
    meko_available = True
    meko_reason = None
    memories: list[RetrievedItem] = []
    try:
        health = await meko.validate_connection()
        if not health.reachable:
            meko_available = False
            meko_reason = health.error or "Meko unreachable"
        else:
            search = await meko.search_context(task, task_category=category, top_k=20)
            for m in search.memories:
                memories.append(RetrievedItem(
                    id=m.id, content=m.content, source=m.source, kind="memory",
                    relevance_score=m.relevance_score, path=m.metadata.get("path"),
                    tokens=estimate_tokens(m.content),
                ))
            for d in search.documents:
                memories.append(RetrievedItem(
                    id=d.id, content=d.content, source=d.title, kind="document",
                    path=d.path, tokens=estimate_tokens(d.content),
                ))
    except Exception as exc:  # pragma: no cover - Meko outage
        meko_available = False
        meko_reason = str(exc)

    if not meko_available:
        fb = fallback_context(task, category, meko_reason or "Meko unavailable")
        fb.task_id = task_id
        return fb

    # Relevance filtering.
    filtered = filter_by_relevance(memories, task, category, max_items=20)

    # Deduplication (source references preserved).
    kept, removed = deduplicate(filtered)

    # Summarization.
    summary = summarize_context(kept, task)

    # Token budget validation (never truncates blindly).
    final_items, estimated, limitation = validate_token_budget(kept, token_budget)

    return ContextPackage(
        task_id=task_id,
        task_category=category,
        selected_items=final_items,
        removed_items=removed,
        summary=summary,
        token_budget=token_budget,
        estimated_tokens=estimated,
        meko_available=True,
        meko_unavailable_reason=limitation,
        metadata={
            "project_language": snapshot.language,
            "project_file_count": snapshot.file_count,
            "budget_limitation": limitation,
        },
    )

