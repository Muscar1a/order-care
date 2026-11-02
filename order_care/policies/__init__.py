"""Policy corpus and RAG retrieval package — PRD §6.2, FR-06."""

from order_care.policies.embeddings import EmbeddingService
from order_care.policies.schemas import (
    CitationVerificationResult,
    PolicyClauseOutput,
    PolicySearchQuery,
)
from order_care.policies.service import (
    format_policy_citation,
    get_clause_by_id,
    load_corpus_into_db,
    search_policies,
    verify_policy_citation,
)

__all__ = [
    "CitationVerificationResult",
    "EmbeddingService",
    "PolicyClauseOutput",
    "PolicySearchQuery",
    "format_policy_citation",
    "get_clause_by_id",
    "load_corpus_into_db",
    "search_policies",
    "verify_policy_citation",
]
