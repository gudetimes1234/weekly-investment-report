"""Embedding service using sentence-transformers."""

import asyncio
from typing import List

from sentence_transformers import SentenceTransformer
import numpy as np

from config import get_settings

settings = get_settings()


class EmbeddingService:
    """Service for generating text embeddings."""

    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.embedding_model
        self._model = None
        self.dimension = settings.embedding_dimension

    @property
    def model(self) -> SentenceTransformer:
        """Lazy load the model."""
        if self._model is None:
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        embedding = self.model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts."""
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        return embeddings.tolist()

    async def embed_async(self, text: str) -> List[float]:
        """Async wrapper for embedding generation."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.embed, text)

    async def embed_batch_async(self, texts: List[str]) -> List[List[float]]:
        """Async wrapper for batch embedding generation."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.embed_batch, texts)

    def create_company_text(self, company: dict) -> str:
        """Create text representation of company for embedding."""
        parts = [
            company.get("name", ""),
            company.get("description", ""),
            company.get("category", ""),
            f"Stage: {company.get('funding_stage', 'Unknown')}",
        ]

        if company.get("customers"):
            customers = company["customers"]
            if isinstance(customers, list):
                parts.append(f"Customers: {', '.join(customers[:5])}")

        if company.get("c_suite"):
            c_suite = company["c_suite"]
            if isinstance(c_suite, list):
                execs = [
                    f"{e.get('name', '')} ({e.get('title', '')})"
                    for e in c_suite[:3]
                    if isinstance(e, dict)
                ]
                if execs:
                    parts.append(f"Leadership: {', '.join(execs)}")

        if company.get("llm_summary"):
            parts.append(company["llm_summary"])

        return " | ".join(filter(None, parts))

    def create_mention_text(self, mention: dict) -> str:
        """Create text representation of a mention for embedding."""
        parts = [
            mention.get("headline", ""),
            mention.get("snippet", ""),
            f"Source: {mention.get('source', 'Unknown')}",
        ]
        return " | ".join(filter(None, parts))

    def cosine_similarity(
        self, embedding1: List[float], embedding2: List[float]
    ) -> float:
        """Calculate cosine similarity between two embeddings."""
        a = np.array(embedding1)
        b = np.array(embedding2)
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


# Singleton instance
embedding_service = EmbeddingService()
