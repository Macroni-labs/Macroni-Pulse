"""Benchmark task definitions (T01–T10).

Each task is a matched software-engineering task used in both the baseline and
Meko-optimized conditions. Every pair shares:

- The same task definition
- The same repository snapshot
- The same agent roles
- The same provider / model versions
- The same system instructions (except the context strategy being tested)
- Equivalent tools and permissions
- Comparable generation settings
- The same quality evaluation

Tasks reference a small seeded demo repository (benchmark/tasks/demo_repo/) so
every run starts from an identical snapshot.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BenchmarkTask:
    id: str
    title: str
    description: str
    category: str  # e.g. "explain", "validation", "bugfix", "auth", ...
    prompt: str  # instruction given to the agents
    seed_files: dict[str, str]  # filename -> starter content (demo repo snapshot)
    quality_criteria: list[str]  # what the quality gate checks
    expected_tokens_hint: str | None = None  # documentation only, never asserted


TASKS: dict[str, BenchmarkTask] = {}


def _register(t: BenchmarkTask) -> None:
    TASKS[t.id] = t


# --------------------------------------------------------------------------- #
# T01: Explain an existing application architecture
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T01",
        title="Explain application architecture",
        description="Produce an architecture overview of the demo application.",
        category="explain",
        prompt=(
            "Explain the architecture of the demo application in benchmark/tasks/demo_repo/. "
            "Describe the main modules, their responsibilities, how data flows through the "
            "system, and the key interfaces. Keep it concise but complete."
        ),
        seed_files={
            "demo_repo/app.py": (
                "from fastapi import FastAPI\n"
                "from demo_repo.services import user_service, order_service\n"
                "app = FastAPI()\n"
                "app.include_router(user_service.router)\n"
                "app.include_router(order_service.router)\n"
            ),
            "demo_repo/services/__init__.py": "",
            "demo_repo/services/user_service.py": (
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/users')\n"
                "@router.get('/{user_id}')\n"
                "def get_user(user_id: int):\n"
                '    return {"id": user_id}\n'
            ),
            "demo_repo/services/order_service.py": (
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/orders')\n"
                "@router.post('/')\n"
                "def create_order(order: dict):\n"
                '    return {"order": order}\n'
            ),
        },
        quality_criteria=[
            "mentions main modules",
            "describes data flow",
            "lists key interfaces",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T02: Add input validation to an existing function
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T02",
        title="Add input validation to an existing function",
        description="Add input validation to the calculate_discount function.",
        category="validation",
        prompt=(
            "In benchmark/tasks/demo_repo/validators.py, add input validation to the "
            "calculate_discount function: reject negative prices, reject discounts outside "
            "0-100, and raise ValueError with clear messages. Keep the existing happy-path "
            "behavior unchanged."
        ),
        seed_files={
            "demo_repo/validators.py": (
                "def calculate_discount(price: float, discount: float) -> float:\n"
                '    return price * (1 - discount / 100)\n'
            ),
        },
        quality_criteria=[
            "rejects negative price",
            "rejects discount < 0 or > 100",
            "raises ValueError",
            "happy path unchanged",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T03: Fix a known API bug
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T03",
        title="Fix a known API bug",
        description="Fix the off-by-one bug in get_page_slice.",
        category="bugfix",
        prompt=(
            "In benchmark/tasks/demo_repo/pagination.py, the get_page_slice function has an "
            "off-by-one bug: page 1 returns items 2..n+1 instead of 1..n. Fix it so page 1 "
            "returns the first page_size items. Do not change the function signature."
        ),
        seed_files={
            "demo_repo/pagination.py": (
                "def get_page_slice(items, page, page_size):\n"
                '    start = (page - 1) * page_size\n'
                "    return items[start : start + page_size + 1]\n"
            ),
        },
        quality_criteria=[
            "page 1 returns first page_size items",
            "signature unchanged",
            "off-by-one fixed",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T04: Add an authentication feature
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T04",
        title="Add an authentication feature",
        description="Add a verify_api_key dependency to the demo app.",
        category="auth",
        prompt=(
            "In benchmark/tasks/demo_repo/auth.py, implement a verify_api_key dependency "
            "that checks the X-API-Key header against a configured key and returns the "
            "authenticated user, or raises 401 if missing/invalid. Export it so routes can "
            "use Depends(verify_api_key)."
        ),
        seed_files={
            "demo_repo/auth.py": (
                "from fastapi import HTTPException, Header\n"
                "API_KEY = 'dev-key'\n"
            ),
        },
        quality_criteria=[
            "checks X-API-Key header",
            "returns user on valid key",
            "raises 401 on missing/invalid key",
            "exported for Depends",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T05: Create a database migration
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T05",
        title="Create a database migration",
        description="Add an Alembic migration creating the audit_log table.",
        category="migration",
        prompt=(
            "In benchmark/tasks/demo_repo/migrations/, create an Alembic migration script "
            "that creates an audit_log table with columns: id (PK), action (string), "
            "user_id (string), created_at (timestamp). Include upgrade() and downgrade()."
        ),
        seed_files={
            "demo_repo/migrations/__init__.py": "",
            "demo_repo/migrations/env.py": (
                "from alembic import context\n"
                "def run_migrations_offline(): pass\n"
                "def run_migrations_online(): pass\n"
            ),
        },
        quality_criteria=[
            "creates audit_log table",
            "columns: id, action, user_id, created_at",
            "upgrade() and downgrade()",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T06: Refactor an existing service
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T06",
        title="Refactor an existing service",
        description="Extract shared logic from user_service into a helper module.",
        category="refactor",
        prompt=(
            "Refactor benchmark/tasks/demo_repo/services/user_service.py: extract the "
            "user-not-found handling into a shared helper in demo_repo/services/helpers.py "
            "and reuse it from user_service. Do not change the API behavior."
        ),
        seed_files={
            "demo_repo/services/__init__.py": "",
            "demo_repo/services/user_service.py": (
                "from fastapi import APIRouter, HTTPException\n"
                "router = APIRouter(prefix='/users')\n"
                "users = {1: {'name': 'Alice'}}\n"
                "@router.get('/{user_id}')\n"
                "def get_user(user_id: int):\n"
                "    if user_id not in users:\n"
                "        raise HTTPException(status_code=404, detail='User not found')\n"
                "    return users[user_id]\n"
            ),
        },
        quality_criteria=[
            "shared helper in helpers.py",
            "user_service reuses helper",
            "API behavior unchanged",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T07: Add API pagination
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T07",
        title="Add API pagination",
        description="Add cursor-based pagination to the list-users endpoint.",
        category="pagination",
        prompt=(
            "Add cursor-based pagination to the list-users endpoint in "
            "benchmark/tasks/demo_repo/services/user_service.py. Support 'limit' and "
            "'cursor' query parameters and return a 'next_cursor' field. Use the existing "
            "users dict as the data source."
        ),
        seed_files={
            "demo_repo/services/__init__.py": "",
            "demo_repo/services/user_service.py": (
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/users')\n"
                "users = {i: {'id': i, 'name': f'User {i}'} for i in range(1, 101)}\n"
                "@router.get('/')\n"
                "def list_users():\n"
                '    return list(users.values())\n'
            ),
        },
        quality_criteria=[
            "limit and cursor parameters",
            "next_cursor field returned",
            "paginated results",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T08: Implement a caching mechanism
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T08",
        title="Implement a caching mechanism",
        description="Add an in-memory TTL cache to the get_user function.",
        category="caching",
        prompt=(
            "Add an in-memory TTL cache (default 60 seconds) to get_user in "
            "benchmark/tasks/demo_repo/services/user_service.py. Repeated calls within "
            "the TTL should return the cached result; expired entries should be refetched. "
            "Add a cache_clear function."
        ),
        seed_files={
            "demo_repo/services/__init__.py": "",
            "demo_repo/services/user_service.py": (
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/users')\n"
                "users = {1: {'name': 'Alice'}}\n"
                "@router.get('/{user_id}')\n"
                "def get_user(user_id: int):\n"
                "    return users.get(user_id)\n"
            ),
        },
        quality_criteria=[
            "TTL cache with default 60s",
            "repeated calls return cached result",
            "expired entries refetched",
            "cache_clear function",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T09: Generate and execute unit tests
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T09",
        title="Generate and execute unit tests",
        description="Write unit tests for calculate_discount and get_page_slice.",
        category="testing",
        prompt=(
            "In benchmark/tasks/demo_repo/tests/, write unit tests for "
            "calculate_discount (validators.py) and get_page_slice (pagination.py). "
            "Cover happy paths and edge cases (negative price, invalid discount, page 1, "
            "last page). Tests must be runnable with pytest."
        ),
        seed_files={
            "demo_repo/validators.py": (
                "def calculate_discount(price: float, discount: float) -> float:\n"
                '    return price * (1 - discount / 100)\n'
            ),
            "demo_repo/pagination.py": (
                "def get_page_slice(items, page, page_size):\n"
                '    start = (page - 1) * page_size\n'
                "    return items[start : start + page_size]\n"
            ),
            "demo_repo/tests/__init__.py": "",
        },
        quality_criteria=[
            "tests for calculate_discount",
            "tests for get_page_slice",
            "edge cases covered",
            "runnable with pytest",
        ],
    ),
)

# --------------------------------------------------------------------------- #
# T10: Add a new module using existing project conventions
# ---------------------------------------------------------------------------
_register(
    BenchmarkTask(
        id="T10",
        title="Add a new module using existing conventions",
        description="Add a health module following the existing service pattern.",
        category="new-module",
        prompt=(
            "Add a new health module to benchmark/tasks/demo_repo/services/health.py "
            "following the existing service convention (APIRouter, prefix, route functions). "
            "Expose GET /health returning {'status': 'ok'} and GET /health/ready returning "
            "{'status': 'ready'}. Register the router in demo_repo/app.py."
        ),
        seed_files={
            "demo_repo/app.py": (
                "from fastapi import FastAPI\n"
                "from demo_repo.services import user_service, order_service\n"
                "app = FastAPI()\n"
                "app.include_router(user_service.router)\n"
                "app.include_router(order_service.router)\n"
            ),
            "demo_repo/services/__init__.py": "",
            "demo_repo/services/user_service.py": (
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/users')\n"
                "@router.get('/{user_id}')\n"
                "def get_user(user_id: int):\n"
                '    return {"id": user_id}\n'
            ),
            "demo_repo/services/order_service.py": (
                "from fastapi import APIRouter\n"
                "router = APIRouter(prefix='/orders')\n"
                "@router.post('/')\n"
                "def create_order(order: dict):\n"
                '    return {"order": order}\n'
            ),
        },
        quality_criteria=[
            "health.py follows service convention",
            "GET /health returns {status: ok}",
            "GET /health/ready returns {status: ready}",
            "router registered in app.py",
        ],
    ),
)


def get_task(task_id: str) -> BenchmarkTask:
    if task_id not in TASKS:
        raise KeyError(f"unknown task {task_id}")
    return TASKS[task_id]


def list_tasks() -> list[BenchmarkTask]:
    return [TASKS[k] for k in sorted(TASKS)]
