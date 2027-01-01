"""Agents package.

Three independently identifiable agent roles:

- Researcher / Planner (researcher.ResearcherAgent)
- Implementer (implementer.ImplementerAgent)
- Reviewer / Quality (reviewer.ReviewerAgent)

Orchestrated by agents.orchestrator.Orchestrator with job states
PENDING / RUNNING / COMPLETED / FAILED / CANCELLED.

Shared base: agents.agent.BaseAgent (run ID, identity, task, session tracking,
measurable usage).
"""

from .agent import AgentIdentity, AgentResult, BaseAgent
from .orchestrator import Job, JobState, Orchestrator
from .researcher import ResearcherAgent
from .implementer import ImplementerAgent
from .reviewer import ReviewerAgent

__all__ = [
    "AgentIdentity",
    "AgentResult",
    "BaseAgent",
    "Job",
    "JobState",
    "Orchestrator",
    "ResearcherAgent",
    "ImplementerAgent",
    "ReviewerAgent",
]
