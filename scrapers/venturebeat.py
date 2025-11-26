"""VentureBeat scraper for startup and tech news."""

import re
from datetime import datetime
from typing import Optional

from bs4 import BeautifulSoup

from .base import AsyncBaseScraper


class VentureBeatScraper(AsyncBaseScraper):
    """Scraper for VentureBeat startup news."""

    RSS_FEEDS = [
        "https://feeds.feedburner.com/venturebeat/SZYF",  # Main feed
    ]

    def __init__(self):
        super().__init__("venturebeat")

    async def scrape(self) -> list[dict]:
        """Scrape VentureBeat RSS feeds."""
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

                    # Skip non-funding/startup related articles
                    if not self._is_relevant(headline, summary):
                        continue

                    # Parse publication date
                    published_at = None
                    if published:
                        try:
                            published_at = datetime.strptime(
                                published, "%a, %d %b %Y %H:%M:%S %z"
                            ).isoformat()
                        except ValueError:
                            try:
                                published_at = datetime.strptime(
                                    published, "%a, %d %b %Y %H:%M:%S %Z"
                                ).isoformat()
                            except ValueError:
                                pass

                    # Clean summary
                    if summary:
                        soup = BeautifulSoup(summary, "html.parser")
                        summary = soup.get_text()[:500]

                    # Extract company and funding info
                    company_name = self._extract_company_name(headline)
                    funding_amount = self.extract_funding_amount(
                        headline + " " + summary
                    )
                    funding_stage = self.extract_funding_stage(headline + " " + summary)
                    mention_type = self._classify_mention(headline, summary)

                    # Create or get company
                    company_id = None
                    if company_name:
                        company = await get_company_by_name(company_name)
                        if company:
                            company_id = company["id"]
                        else:
                            new_company = await upsert_company(
                                {
                                    "name": company_name,
                                    "normalized_name": self.normalize_company_name(
                                        company_name
                                    ),
                                    "funding_stage": funding_stage,
                                    "last_funding_amount": funding_amount,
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

    def _is_relevant(self, headline: str, summary: str) -> bool:
        """Check if article is relevant to startup tracking."""
        text = (headline + " " + summary).lower()

        relevant_keywords = [
            "startup",
            "funding",
            "raises",
            "series",
            "seed",
            "venture",
            "investment",
            "launches",
            "ai startup",
            "saas",
            "enterprise",
        ]

        return any(keyword in text for keyword in relevant_keywords)

    def _extract_company_name(self, headline: str) -> Optional[str]:
        """Extract company name from headline."""
        patterns = [
            r"^([A-Z][A-Za-z0-9\s]+?)\s+raises",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+secures",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+launches",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+announces",
            r"^([A-Z][A-Za-z0-9\s]+?)\s+lands",
            r"^([A-Z][A-Za-z0-9\s]+?)'s\s+",
        ]

        for pattern in patterns:
            match = re.search(pattern, headline)
            if match:
                name = match.group(1).strip()
                if name.lower() not in ["this", "the", "a", "an", "how", "why"]:
                    return name

        return None

    def _classify_mention(self, headline: str, summary: str) -> str:
        """Classify the type of mention."""
        text = (headline + " " + summary).lower()

        if any(
            word in text
            for word in ["raises", "funding", "series", "seed", "investment"]
        ):
            return "funding"
        if any(word in text for word in ["launches", "release", "announces product"]):
            return "product"
        if any(word in text for word in ["hires", "appoints", "joins"]):
            return "hiring"
        if any(word in text for word in ["partners", "partnership"]):
            return "partnership"

        return "other"
