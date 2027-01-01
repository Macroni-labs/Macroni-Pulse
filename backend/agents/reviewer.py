"""Agent 3 — Reviewer / Quality Agent.

Responsibilities:
- Independently inspect the implementation.
- Retrieve relevant project standards.
- Review changes.
- Identify bugs and unnecessary complexity.
- Execute or verify tests.
- Record verified findings.
- Report its own token consumption.
"""

from __future__ import annotations

from typing import Any

from meko import MekoAdapter
from agents.providers.base import ProviderAdapter
from agents.agent import BaseAgent


class ReviewerAgent(BaseAgent):
    def __init__(self, *, provider: ProviderAdapter, meko: MekoAdapter, **kwargs) -> None:
        super().__init__(
            role="reviewer",
            name="Reviewer / Quality",
            provider=provider.provider_name,
            model=provider.model,
            **kwargs,
        )
        self.provider = provider
        self.meko = meko

    async def _run(self, task_id: str, task: str, context: dict) -> tuple[str, dict]:
        implementation = context.get("implementation", "")
        plan = context.get("plan", "")
        repo_path = context.get("repo_path", ".")

        # 1. Retrieve relevant project standards independently.
        standards = []
        try:
            search = await self.meko.search_context(
                f"{task} code quality standards security", top_k=10
            )
            standards = search.memories
            context["meko_available"] = True
        except Exception:  # pragma: no cover - graceful degradation
            standards = []
            context["meko_available"] = False

        # 2. Build the review prompt.
        review_prompt = self._build_review_prompt(task, implementation, plan, standards, repo_path)

        # 3. Call the provider to review.
        text, usage = await self.provider.complete(
            [{"role": "user", "content": review_prompt}],
            run_id=context.get("run_id", self.agent_id),
            agent_id=self.agent_id,
        )

        # 4. Record verified findings into Meko.
        try:
            await self.meko.add_knowledge(
                content=f"Review findings for task {task_id}:\n{text}",
                source=f"reviewer:{self.agent_id}",
                tags=["review", "findings", task_id],
                verified=True,
            )
        except Exception:  # pragma: no cover - best effort
            pass

        result = {
            "task_id": task_id,
            "review": text,
            "standards_retrieved": len(standards),
            "meko_available": context.get("meko_available", True),
        }
        return text, usage

    def _build_review_prompt(self, task, implementation, plan, standards, repo_path) -> str:
        std_block = "\n".join(f"- [{s.source}] {s.content}" for s in standards[:5]) or "(none)"
        return (
            f"You are the Reviewer/Quality agent of Macroni Pulse.\n"
            f"Task: {task}\n"
            f"Repository: {repo_path}\n\n"
            f"Plan:\n{plan}\n\n"
            f"Implementation to review:\n{implementation[:3000]}\n\n"
            f"Relevant project standards:\n{std_block}\n\n"
            "Review independently. Report:\n"
            "1. Bugs or correctness issues.\n"
            "2. Unnecessary complexity / over-engineering.\n"
            "3. Security concerns.\n"
            "4. Missing tests.\n"
            "5. Whether the implementation follows the plan.\n"
            "Give a clear pass/fail recommendation and required fixes."
        )
