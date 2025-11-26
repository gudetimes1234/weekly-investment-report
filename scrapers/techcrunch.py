"""TechCrunch scraper for startup news and funding announcements."""

import re
from datetime import datetime
from typing import Optional

from bs4 import BeautifulSoup

from .base import AsyncBaseScraper


class TechCrunchScraper(AsyncBaseScraper):
    """Scraper for TechCrunch startup and funding news."""

    RSS_FEEDS = [
        "https://techcrunch.com/category/startups/feed/",
        "https://techcrunch.com/category/venture/feed/",
        "https://techcrunch.com/category/fundings-exits/feed/",
    ]

    def __init__(self):
        super().__init__("techcrunch")

    async def scrape(self) -> list[dict]:
        """Scrape TechCrunch RSS feeds for startup news."""
        from db import check_mention_exists, insert_mention, get_company_by_name, upsert_company

        results = []

        for feed_url in self.RSS_FEEDS:
            entries = await self.fetch_rss(feed_url)
            self.items_found += len(entries)

            for entry in entries:
                try:
                    url = entry.get("link", "")

                    # Skip if already exists
                    if await check_mention_exists(url):
                        continue

                    headline = entry.get("title", "")
                    published = entry.get("published", "")
                    summary = entry.get("summary", "")

                    # Parse publication date
                    published_at = None
                    if published:
                        try:
                            published_at = datetime.strptime(
                                published, "%a, %d %b %Y %H:%M:%S %z"
                            ).isoformat()
                        except ValueError:
                            pass

                    # Clean summary (remove HTML)
                    if summary:
                        soup = BeautifulSoup(summary, "html.parser")
                        summary = soup.get_text()[:500]

                    # Extract company name and funding info from headline
                    company_name = self._extract_company_name(headline)
                    funding_amount = self.extract_funding_amount(headline + " " + summary)
                    funding_stage = self.extract_funding_stage(headline + " " + summary)

                    # Determine mention type
                    mention_type = self._classify_mention(headline, summary)

                    # Create or get company
                    company_id = None
                    if company_name:
                        company = await get_company_by_name(company_name)
                        if company:
                            company_id = company["id"]
                        else:
                            # Create new company
                            new_company = await upsert_company(
                                {
                                    "name": company_name,
                                    "normalized_name": self.normalize_company_name(
                                        company_name
                                    ),
                                    "funding_stage": funding_stage,
                                    "last_funding_amount": funding_amount,
                                    "last_funding_date": (
                                        published_at[:10] if published_at else None
                                    ),
                                }
                            )
                            if new_company:
                                company_id = new_company["id"]
                                self.items_new += 1

                    # Insert mention
                    mention_data = {
                        "company_id": company_id,
                        "source": self.name,
                        "headline": headline,
                        "url": url,
                        "published_at": published_at,
                        "mention_type": mention_type,
                        "snippet": summary,
                        "llm_extracted_data": {
                            "funding_amount": funding_amount,
                            "funding_stage": funding_stage,
                        },
                    }

                    await insert_mention(mention_data)
                    results.append(mention_data)

                except Exception as e:
                    self.errors.append(
                        {"entry": entry.get("link", "unknown"), "error": str(e)}
                    )

        return results

    def _extract_company_name(self, headline: str) -> Optional[str]:
        """Extract company name from headline."""
        # Common patterns
        patterns = [
            r"^([A-Z][A-Za-z0-9\s]+?)\s+raises",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+secures",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+gets",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+closes",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+lands",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+nabs",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+bags",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+announces",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+launches",
            r"^([A-Z][A-Za-z0-9\s]+?),\s+",
        ]

        for pattern in patterns:
            match = re.search(pattern, headline)
            if match:
                name = match.group(1).strip()
                # Filter out common non-company words
                if name.lower() not in [
                    "this",
                    "the",
                    "a",
                    "an",
                    "how",
                    "why",
                    "what",
                ]:
                    return name

        return None

    def _classify_mention(self, headline: str, summary: str) -> str:
        """Classify the type of mention."""
        text = (headline + " " + summary).lower()

        if any(
            word in text
            for word in ["raises", "funding", "series", "seed", "investment", "million", "billion"]
        ):
            return "funding"
        if any(word in text for word in ["launches", "release", "announces", "new product"]):
            return "product"
        if any(word in text for word in ["hires", "appoints", "joins", "ceo", "cto"]):
            return "hiring"
        if any(word in text for word in ["partners", "partnership", "teams up"]):
            return "partnership"
        if any(word in text for word in ["customer", "signs", "wins contract"]):
            return "customer"

        return "other"
