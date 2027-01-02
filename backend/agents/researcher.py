"""Agent 1 — Researcher / Planner.

Responsibilities:
- Understand task requirements.
- Inspect relevant project architecture.
- Retrieve useful project knowledge (Meko).
- Identify existing implementations.
- Save verified findings into Meko.
- Produce a structured task plan.

The researcher does not write implementation code. It produces a plan artifact
that the implementer consumes.
"""

from __future__ import annotations

from typing import Any

from meko import MekoAdapter
from agents.providers.base import ProviderAdapter
from agents.agent import BaseAgent, AgentResult


class ResearcherAgent(BaseAgent):
    def __init__(self, *, provider: ProviderAdapter, meko: MekoAdapter, **kwargs) -> None:
        super().__init__(
            role="researcher",
            name="Researcher / Planner",
            provider=provider.provider_name,
            model=provider.model,
            **kwargs,
        )
        self.provider = provider
        self.meko = meko

    async def _run(self, task_id: str, task: str, context: dict) -> tuple[str, dict]:
        repo_path = context.get("repo_path", ".")
        task_category = context.get("task_category")
        condition = context.get("condition", "baseline")

        # 1. Retrieve useful project knowledge from Meko (independent retrieval).
        # Baseline condition does NOT use Meko (fair no-context baseline).
        memories = []
        docs = []
        if condition == "meko-optimized":
            try:
                search = await self.meko.search_context(
                    task, task_category=task_category, top_k=10
                )
                memories = search.memories
                docs = search.documents
                context["meko_available"] = True
            except Exception as exc:  # pragma: no cover - Meko outage
                memories = []
                docs = []
                context["meko_available"] = False
        else:
            context["meko_available"] = False

        # 2. Identify existing implementations in the repo (repo intelligence).
        existing = context.get("existing_implementations", [])

        # 3. Build the plan prompt with retrieved context.
        plan_prompt = self._build_plan_prompt(task, memories, docs, existing, repo_path)

        # 4. Call the provider to produce the structured plan.
        text, usage = await self.provider.complete(
            [{"role": "user", "content": plan_prompt}],
            run_id=context.get("run_id", self.agent_id),
            agent_id=self.agent_id,
        )

        # 5. Save verified findings into Meko (the plan itself is a finding).
        # Only in the optimized condition, to avoid leaking baseline context.
        if condition == "meko-optimized":
            try:
                await self.meko.add_knowledge(
                    content=f"Plan for task {task_id}: {task}\n\n{text}",
                    source=f"researcher:{self.agent_id}",
                    tags=["plan", task_id],
                    verified=False,  # plan is a proposal, verified by reviewer later
                )
            except Exception:  # pragma: no cover - best effort
                pass

        result = {
            "task_id": task_id,
            "plan": text,
            "memories_retrieved": len(memories),
            "documents_retrieved": len(docs),
            "meko_available": context.get("meko_available", True),
            "existing_implementations": existing,
        }
        return text, usage

    def _build_plan_prompt(
        self, task: str, memories, docs, existing, repo_path: str
    ) -> str:
        mem_block = "\n".join(
            f"- [{m.source}] {m.content}" for m in memories[:5]
        ) or "(no project memories retrieved)"
        doc_block = "\n".join(
            f"- {d.title} ({d.path or d.id})" for d in docs[:5]
        ) or "(no project docs retrieved)"
        existing_block = "\n".join(f"- {e}" for e in existing[:5]) or "(none identified)"
        return (
            f"You are the Researcher/Planner agent of Macroni Pulse.\n"
            f"Task: {task}\n"
            f"Repository: {repo_path}\n\n"
            f"Retrieved project memories:\n{mem_block}\n\n"
            f"Retrieved project docs:\n{doc_block}\n\n"
            f"Existing implementations identified:\n{existing_block}\n\n"
            "Produce a structured task plan with: (1) objective, (2) files to "
            "inspect, (3) reusable components/dependencies, (4) implementation "
            "steps, (5) tests to add, (6) risks. Keep it concise. Do not write "
            "implementation code — planning only."
        )
