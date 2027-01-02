"""Agent 2 — Implementer.

Responsibilities:
- Retrieve relevant Meko context independently.
- Inspect existing code.
- Follow established project conventions.
- Reuse existing dependencies and components.
- Implement the requested change.
- Generate appropriate tests.
- Report its token consumption.
"""

from __future__ import annotations

from typing import Any

from context.pipeline import optimize_context
from meko import MekoAdapter
from agents.providers.base import ProviderAdapter
from agents.agent import BaseAgent


class ImplementerAgent(BaseAgent):
    def __init__(self, *, provider: ProviderAdapter, meko: MekoAdapter, **kwargs) -> None:
        super().__init__(
            role="implementer",
            name="Implementer",
            provider=provider.provider_name,
            model=provider.model,
            **kwargs,
        )
        self.provider = provider
        self.meko = meko

    async def _run(self, task_id: str, task: str, context: dict) -> tuple[str, dict]:
        plan = context.get("plan", "")
        repo_path = context.get("repo_path", ".")
        optimization_mode = context.get("optimization_mode", "full")
        condition = context.get("condition", "baseline")

        # Context strategy differs by condition:
        #   baseline      -> no Meko, raw task input only (fair baseline).
        #   meko-optimized -> full optimization pipeline via shared Meko datapack.
        context_package = None
        if condition == "meko-optimized":
            context_package = await optimize_context(
                task=task,
                task_id=task_id,
                meko=self.meko,
                task_category=context.get("task_category"),
                token_budget=context.get("token_budget"),
                repo_path=repo_path,
            )
            context["meko_available"] = context_package.meko_available
        else:
            context["meko_available"] = False

        selected = (
            context_package.selected_items if context_package else []
        )
        removed = context_package.removed_items if context_package else []
        summary = context_package.summary if context_package else None

        # Build the implementation prompt emphasizing reuse & minimal change.
        impl_prompt = self._build_impl_prompt(
            task, plan, selected, removed, summary, repo_path, optimization_mode,
            context_package,
        )

        # Call the provider to implement.
        text, usage = await self.provider.complete(
            [{"role": "user", "content": impl_prompt}],
            run_id=context.get("run_id", self.agent_id),
            agent_id=self.agent_id,
        )

        # Record what was implemented (best-effort knowledge share).
        try:
            await self.meko.add_knowledge(
                content=f"Implementation for task {task_id}: {task}\n\n{text[:2000]}",
                source=f"implementer:{self.agent_id}",
                tags=["implementation", task_id],
                verified=False,
            )
        except Exception:  # pragma: no cover - best effort
            pass

        result = {
            "task_id": task_id,
            "implementation": text,
            "memories_retrieved": len(selected),
            "context_removed_as_redundant": len(removed),
            "context_token_budget": context_package.token_budget if context_package else None,
            "context_estimated_tokens": context_package.estimated_tokens if context_package else 0,
            "meko_available": context.get("meko_available", False),
            "meko_adapter": self.meko.name,
            "optimization_mode": optimization_mode,
            "context_package": context_package.to_dict() if context_package else None,
        }
        return text, usage

    def _build_impl_prompt(
        self, task, plan, selected, removed, summary, repo_path, mode,
        context_package=None,
    ) -> str:
        mem_block = "\n".join(
            f"- [{i.source}] {i.content}" for i in selected[:5]
        ) or "(none)"
        removed_block = "\n".join(
            f"- [{i.source}] {i.content[:80]}..." for i in removed[:5]
        ) or "(none)"
        budget_line = ""
        if context_package:
            budget_line = (
                f"\nContext token budget: {context_package.token_budget}\n"
                f"Estimated context tokens: {context_package.estimated_tokens}\n"
            )
        return (
            f"You are the Implementer agent of Macroni Pulse.\n"
            f"Task: {task}\n"
            f"Repository: {repo_path}\n"
            f"Optimization mode: {mode}{budget_line}"
            f"Plan (from Researcher):\n{plan}\n\n"
            f"Optimized context (selected, de-duplicated, relevance-filtered):\n{mem_block}\n\n"
            f"Context removed as redundant:\n{removed_block}\n\n"
            f"Context summary:\n{summary or '(none)'}\n\n"
            "Implement the change following these rules:\n"
            "1. Reuse existing code, components and dependencies before adding new ones.\n"
            "2. Make the smallest complete change that fully solves the task.\n"
            "3. Do not cut validation, error handling, or security.\n"
            "4. Add appropriate tests for any non-trivial logic.\n"
            "5. Follow the repository's existing conventions.\n"
            "Report what you changed, what you reused, and any risks."
        )
