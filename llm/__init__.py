"""LLM module for company analysis and embeddings."""

from .client import OllamaClient, llm_client
from .embeddings import EmbeddingService, embedding_service
from .analyzer import (
    analyze_company,
    extract_mention_data,
    generate_company_embedding,
    batch_analyze_companies,
)
from .prompts import (
    COMPANY_ANALYSIS_SYSTEM,
    COMPANY_ANALYSIS_PROMPT,
    MENTION_EXTRACTION_PROMPT,
    WEEKLY_SUMMARY_PROMPT,
)

__all__ = [
    "OllamaClient",
    "llm_client",
    "EmbeddingService",
    "embedding_service",
    "analyze_company",
    "extract_mention_data",
    "generate_company_embedding",
    "batch_analyze_companies",
    "COMPANY_ANALYSIS_SYSTEM",
    "COMPANY_ANALYSIS_PROMPT",
    "MENTION_EXTRACTION_PROMPT",
    "WEEKLY_SUMMARY_PROMPT",
]
