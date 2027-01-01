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

        # 1. Retrieve relevant Meko context independently (own retrieval, not the researcher's).
        memories = []
        docs = []
        try:
            search = await self.meko.search_context(
                task, task_category=context.get("task_category"), top_k=10
            )
            memories = search.memories
            docs = search.documents
            context["meko_available"] = True
        except Exception:  # pragma: no cover - graceful degradation
            memories = []
            docs = []
            context["meko_available"] = False

        # 2. Build the implementation prompt emphasizing reuse & minimal change.
        impl_prompt = self._build_impl_prompt(
            task, plan, memories, docs, repo_path, optimization_mode
        )

        # 3. Call the provider to implement.
        text, usage = await self.provider.complete(
            [{"role": "user", "content": impl_prompt}],
            run_id=context.get("run_id", self.agent_id),
            agent_id=self.agent_id,
        )

        # 4. Record what was implemented (best-effort knowledge share).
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
            "memories_retrieved": len(memories),
            "documents_retrieved": len(docs),
            "meko_available": context.get("meko_available", True),
            "optimization_mode": optimization_mode,
        }
        return text, usage

    def _build_impl_prompt(
        self, task, plan, memories, docs, repo_path, mode
    ) -> str:
        mem_block = "\n".join(f"- [{m.source}] {m.content}" for m in memories[:5]) or "(none)"
        doc_block = "\n".join(f"- {d.title}" for d in docs[:5]) or "(none)"
        return (
            f"You are the Implementer agent of Macroni Pulse.\n"
            f"Task: {task}\n"
            f"Repository: {repo_path}\n"
            f"Optimization mode: {mode}\n\n"
            f"Plan (from Researcher):\n{plan}\n\n"
            f"Relevant Meko memories:\n{mem_block}\n\n"
            f"Relevant docs:\n{doc_block}\n\n"
            "Implement the change following these rules:\n"
            "1. Reuse existing code, components and dependencies before adding new ones.\n"
            "2. Make the smallest complete change that fully solves the task.\n"
            "3. Do not cut validation, error handling, or security.\n"
            "4. Add appropriate tests for any non-trivial logic.\n"
            "5. Follow the repository's existing conventions.\n"
            "Report what you changed, what you reused, and any risks."
        )
