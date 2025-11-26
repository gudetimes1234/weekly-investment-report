"""Base scraper class with common functionality."""

import asyncio
import random
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Tuple

import httpx
from bs4 import BeautifulSoup
import feedparser

from config import get_settings

settings = get_settings()


class AsyncBaseScraper(ABC):
    """Base class for all async scrapers."""

    def __init__(self, name: str):
        self.name = name
        self.min_delay = settings.scraper_min_delay
        self.max_delay = settings.scraper_max_delay
        self.max_retries = settings.scraper_max_retries
        self.errors: list[dict] = []
        self.items_found = 0
        self.items_new = 0
        self.items_updated = 0

    def _get_headers(self) -> dict:
        """Get request headers."""
        return {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }

    async def fetch(
        self, url: str, cache: bool = True
    ) -> Tuple[Optional[BeautifulSoup], Optional[str]]:
        """Fetch URL with rate limiting and retries. Returns (soup, raw_html)."""
        # Import here to avoid circular imports
        from db import insert_raw_scrape

        async with httpx.AsyncClient(
            headers=self._get_headers(),
            timeout=20.0,
            follow_redirects=True,
        ) as client:
            for attempt in range(self.max_retries):
                try:
                    await asyncio.sleep(
                        random.uniform(self.min_delay, self.max_delay)
                    )
                    response = await client.get(url)
                    response.raise_for_status()
                    html = response.text

                    # Cache raw HTML
                    if cache:
                        await insert_raw_scrape(
                            {
                                "source": self.name,
                                "url": url,
                                "raw_html": html,
                                "processing_status": "pending",
                            }
                        )

                    return BeautifulSoup(html, "lxml"), html
                except httpx.HTTPStatusError as e:
                    if attempt == self.max_retries - 1:
                        self.errors.append(
                            {"url": url, "error": f"HTTP {e.response.status_code}"}
                        )
                        return None, None
                    await asyncio.sleep(2**attempt)
                except Exception as e:
                    if attempt == self.max_retries - 1:
                        self.errors.append({"url": url, "error": str(e)})
                        return None, None
                    await asyncio.sleep(2**attempt)
        return None, None

    async def fetch_json(self, url: str) -> Optional[dict]:
        """Fetch JSON from URL."""
        async with httpx.AsyncClient(
            headers=self._get_headers(),
            timeout=20.0,
            follow_redirects=True,
        ) as client:
            for attempt in range(self.max_retries):
                try:
                    await asyncio.sleep(
                        random.uniform(self.min_delay, self.max_delay)
                    )
                    response = await client.get(url)
                    response.raise_for_status()
                    return response.json()
                except Exception as e:
                    if attempt == self.max_retries - 1:
                        self.errors.append({"url": url, "error": str(e)})
                        return None
                    await asyncio.sleep(2**attempt)
        return None

    async def fetch_rss(self, url: str) -> list[dict]:
        """Fetch and parse RSS feed."""
        async with httpx.AsyncClient(
            headers=self._get_headers(),
            timeout=15.0,
        ) as client:
            try:
                response = await client.get(url)
                feed = feedparser.parse(response.text)
                return feed.entries
            except Exception as e:
                self.errors.append({"url": url, "error": str(e)})
                return []

    async def generate_embedding(self, text: str) -> list[float]:
        """Generate embedding for text."""
        from llm.embeddings import embedding_service

        return await embedding_service.embed_async(text)

    def normalize_company_name(self, name: str) -> str:
        """Normalize company name for deduplication."""
        import re

        # Remove common suffixes
        name = re.sub(
            r"\s*(Inc\.?|LLC|Ltd\.?|Corp\.?|Co\.?|Company|Technologies|Labs?)\.?\s*$",
            "",
            name,
            flags=re.IGNORECASE,
        )
        # Lowercase and remove spaces
        return name.lower().replace(" ", "").replace("-", "").replace(".", "")

    def extract_funding_amount(self, text: str) -> Optional[int]:
        """Extract funding amount in millions from text."""
        import re

        # Match patterns like "$50M", "$50 million", "50 million"
        patterns = [
            r"\$(\d+(?:\.\d+)?)\s*[mM](?:illion)?",
            r"\$(\d+(?:\.\d+)?)\s*[bB](?:illion)?",
            r"(\d+(?:\.\d+)?)\s*million\s*(?:dollars?)?",
            r"(\d+(?:\.\d+)?)\s*billion\s*(?:dollars?)?",
        ]

        for i, pattern in enumerate(patterns):
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount = float(match.group(1))
                # Convert billions to millions
                if i in [1, 3]:  # billion patterns
                    amount *= 1000
                return int(amount)
        return None

    def extract_funding_stage(self, text: str) -> Optional[str]:
        """Extract funding stage from text."""
        import re

        text_lower = text.lower()

        # Series patterns
        series_match = re.search(r"series\s*([a-f])", text_lower)
        if series_match:
            return series_match.group(1).upper()

        # Other stage patterns
        if "seed" in text_lower:
            return "Seed"
        if "pre-seed" in text_lower:
            return "Pre-Seed"
        if "ipo" in text_lower or "public" in text_lower:
            return "Public"

        return None

    @abstractmethod
    async def scrape(self) -> list[dict]:
        """Run the scraper, return list of company/mention dicts."""
        pass

    async def run(self) -> dict:
        """Execute scraper with logging."""
        from db import log_scrape

        started_at = datetime.utcnow()

        try:
            results = await self.scrape()
            status = "success" if not self.errors else "partial"
        except Exception as e:
            results = []
            status = "failed"
            self.errors.append({"error": str(e)})

        log = {
            "source": self.name,
            "started_at": started_at.isoformat(),
            "finished_at": datetime.utcnow().isoformat(),
            "status": status,
            "items_found": self.items_found,
            "items_new": self.items_new,
            "items_updated": self.items_updated,
            "errors": self.errors,
        }

        await log_scrape(log)
        return {"results": results, "log": log}
