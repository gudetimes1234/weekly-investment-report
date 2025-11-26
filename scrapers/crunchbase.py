"""Crunchbase scraper for company and funding data."""

import re
from datetime import datetime
from typing import Optional

from .base import AsyncBaseScraper
from config import get_settings

settings = get_settings()


class CrunchbaseScraper(AsyncBaseScraper):
    """Scraper for Crunchbase company data."""

    # Note: Crunchbase requires API access for full data
    # This scraper uses public RSS/web data where available
    RSS_URL = "https://news.crunchbase.com/feed/"
    DAILY_URL = "https://www.crunchbase.com/lists/daily-funding-rounds"

    def __init__(self):
        super().__init__("crunchbase")
        self.api_key = settings.crunchbase_api_key

    async def scrape(self) -> list[dict]:
        """Scrape Crunchbase for funding news."""
        from db import check_mention_exists, insert_mention, get_company_by_name, upsert_company

        results = []

        # Scrape RSS feed for Crunchbase News
        entries = await self.fetch_rss(self.RSS_URL)
        self.items_found = len(entries)

        for entry in entries:
            try:
                url = entry.get("link", "")

                # Skip if already exists
                if await check_mention_exists(url):
                    continue

                headline = entry.get("title", "")
                published = entry.get("published", "")
                summary = entry.get("summary", "")

                # Only process funding-related articles
                if not self._is_funding_article(headline, summary):
                    continue

                # Parse publication date
                published_at = None
                if published:
                    for fmt in [
                        "%a, %d %b %Y %H:%M:%S %z",
                        "%a, %d %b %Y %H:%M:%S %Z",
                        "%Y-%m-%dT%H:%M:%S%z",
                    ]:
                        try:
                            published_at = datetime.strptime(published, fmt).isoformat()
                            break
                        except ValueError:
                            continue

                # Extract company and funding info
                company_name = self._extract_company_name(headline)
                funding_amount = self.extract_funding_amount(headline + " " + summary)
                funding_stage = self.extract_funding_stage(headline + " " + summary)
                investors = self._extract_investors(headline + " " + summary)

                # Create or get company
                company_id = None
                if company_name:
                    company = await get_company_by_name(company_name)
                    if company:
                        company_id = company["id"]
                        # Update funding info if we have new data
                        if funding_amount or funding_stage:
                            self.items_updated += 1
                    else:
                        new_company = await upsert_company(
                            {
                                "name": company_name,
                                "normalized_name": self.normalize_company_name(company_name),
                                "funding_stage": funding_stage,
                                "last_funding_amount": funding_amount,
                                "last_funding_date": published_at[:10] if published_at else None,
                                "investors": investors,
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
                    "mention_type": "funding",
                    "snippet": summary[:500] if summary else None,
                    "llm_extracted_data": {
                        "funding_amount": funding_amount,
                        "funding_stage": funding_stage,
                        "investors": investors,
                    },
                }

                await insert_mention(mention_data)
                results.append(mention_data)

            except Exception as e:
                self.errors.append({"entry": entry.get("link", "unknown"), "error": str(e)})

        return results

    def _is_funding_article(self, headline: str, summary: str) -> bool:
        """Check if article is about funding."""
        text = (headline + " " + summary).lower()
        funding_keywords = [
            "raises",
            "funding",
            "series",
            "seed",
            "investment",
            "million",
            "billion",
            "round",
            "venture",
            "led by",
            "backed",
        ]
        return any(keyword in text for keyword in funding_keywords)

    def _extract_company_name(self, headline: str) -> Optional[str]:
        """Extract company name from headline."""
        patterns = [
            r"^([A-Z][A-Za-z0-9\s\.]+?)\s+Raises",
            r"^([A-Z][A-Za-z0-9\s\.]+?)\s+Secures",
            r"^([A-Z][A-Za-z0-9\s\.]+?)\s+Closes",
            r"^([A-Z][A-Za-z0-9\s\.]+?)\s+Lands",
            r"^([A-Z][A-Za-z0-9\s\.]+?)\s+Gets",
            r"^([A-Z][A-Za-z0-9\s\.]+?)\s+Bags",
            r"^([A-Z][A-Za-z0-9\s\.]+?)\s+Nabs",
        ]

        for pattern in patterns:
            match = re.search(pattern, headline)
            if match:
                name = match.group(1).strip()
                # Clean up common suffixes
                name = re.sub(r"\s+(Inc|LLC|Ltd|Corp)\.?$", "", name, flags=re.I)
                if len(name) > 2:
                    return name

        return None

    def _extract_investors(self, text: str) -> list[str]:
        """Extract investor names from text."""
        investors = []

        # Pattern: "led by [Investor Name]"
        led_by = re.findall(r"led by ([A-Z][A-Za-z\s&]+?)(?:,|\.|with|and|$)", text)
        investors.extend([i.strip() for i in led_by])

        # Pattern: "with participation from [Investor Name]"
        participation = re.findall(
            r"participation from ([A-Z][A-Za-z\s&,]+?)(?:\.|$)", text
        )
        for p in participation:
            # Split on commas and 'and'
            parts = re.split(r",\s*|\s+and\s+", p)
            investors.extend([part.strip() for part in parts if part.strip()])

        # Clean and dedupe
        cleaned = []
        for inv in investors:
            inv = inv.strip()
            if inv and len(inv) > 2 and inv not in cleaned:
                cleaned.append(inv)

        return cleaned[:10]  # Limit to 10 investors
