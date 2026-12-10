"""
Data contracts for the reranking module (core/reranking).

These models define the standard input and output of the reranker.
The Retrieval service produces a list of RetrievedItem objects, and the
RAG pipeline consumes a list of RerankedItem objects.
The ad identifier and the original payload are never modified here.
"""

from typing import Any

from pydantic import BaseModel, Field


class RetrievedItem(BaseModel):
    """One ad returned by the Retrieval service."""

    id: str | int
    score: float = 0.0
    payload: dict[str, Any] = Field(default_factory=dict)


class RerankRequest(BaseModel):
    """Input of the reranker."""

    query: str = Field(min_length=1)
    results: list[RetrievedItem]
    top_n_input: int | None = None   # how many retrieved items to send to the model
    top_n_output: int | None = None  # how many items to return after reranking


class RerankedItem(BaseModel):
    """One ad after reranking. id and payload are copied unchanged."""

    id: str | int
    rank: int
    rerank_score: float
    retrieval_score: float
    payload: dict[str, Any] = Field(default_factory=dict)


class RerankResponse(BaseModel):
    """Output of the reranker."""

    query: str
    results: list[RerankedItem]
    model: str = ""
    latency_ms: float = 0.0
    fallback_used: bool = False  # True if reranking failed and the original order was kept