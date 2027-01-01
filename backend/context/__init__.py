"""Context optimization package.

Pipeline: task classification -> project context analysis -> Meko retrieval
-> relevance filtering -> deduplication -> summarization -> token budget
validation. Graceful fallback when Meko is unavailable.

- :mod:`backend.context.pipeline` — pipeline functions and data models.
"""
