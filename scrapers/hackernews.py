"""Hacker News scraper for startup discussions and launches."""

from datetime import datetime
from typing import Optional

from .base import AsyncBaseScraper


class HackerNewsScraper(AsyncBaseScraper):
    """Scraper for Hacker News startup-related posts."""

    API_BASE = "https://hacker-news.firebaseio.com/v0"
    ALGOLIA_API = "https://hn.algolia.com/api/v1"

    def __init__(self):
        super().__init__("hackernews")

    async def scrape(self) -> list[dict]:
        """Scrape Hacker News for startup-related posts."""
        from db import check_mention_exists, insert_mention, get_company_by_name, upsert_company

        results = []

        # Search for startup-related posts
        search_queries = [
            "Show HN",
            "Launch HN",
            "YC",
            "Series A",
            "Series B",
            "raised funding",
            "startup",
        ]

        for query in search_queries:
            data = await self._search_algolia(query)
            if not data:
                continue

            hits = data.get("hits", [])
            self.items_found += len(hits)

            for hit in hits[:20]:  # Limit per query
                try:
                    url = f"https://news.ycombinator.com/item?id={hit.get('objectID', '')}"

                    # Skip if already exists
                    if await check_mention_exists(url):
                        continue

                    title = hit.get("title", "")
                    if not title:
                        continue

                    # Parse date
                    created_at = hit.get("created_at")
                    published_at = None
                    if created_at:
                        try:
                            published_at = datetime.fromisoformat(
                                created_at.replace("Z", "+00:00")
                            ).isoformat()
                        except ValueError:
                            pass

                    # Check if it's a Show HN or Launch HN
                    is_launch = title.startswith("Show HN:") or title.startswith(
                        "Launch HN:"
                    )

                    # Extract company name
                    company_name = self._extract_company_name(title, hit.get("url", ""))
                    mention_type = "product" if is_launch else "other"

                    # Determine importance based on points
                    points = hit.get("points", 0)
                    importance = min(1.0, points / 500) if points else 0.1

                    # Create or get company
                    company_id = None
                    if company_name:
                        company = await get_company_by_name(company_name)
                        if company:
                            company_id = company["id"]
                        elif is_launch:
                            # Create new company for Show HN posts
                            new_company = await upsert_company(
                                {
                                    "name": company_name,
                                    "normalized_name": self.normalize_company_name(
                                        company_name
                                    ),
                                    "website_url": hit.get("url"),
                                }
                            )
                            if new_company:
                                company_id = new_company["id"]
                                self.items_new += 1

                    # Insert mention
                    mention_data = {
                        "company_id": company_id,
                        "source": self.name,
                        "headline": title,
                        "url": url,
                        "published_at": published_at,
                        "mention_type": mention_type,
                        "importance": importance,
                        "snippet": hit.get("story_text", "")[:500] if hit.get("story_text") else None,
                        "llm_extracted_data": {
                            "points": points,
                            "num_comments": hit.get("num_comments", 0),
                            "author": hit.get("author"),
                            "original_url": hit.get("url"),
                        },
                    }

                    await insert_mention(mention_data)
                    results.append(mention_data)

                except Exception as e:
                    self.errors.append(
                        {"item": hit.get("objectID", "unknown"), "error": str(e)}
                    )

        return results

    async def _search_algolia(self, query: str) -> Optional[dict]:
        """Search Hacker News using Algolia API."""
        url = f"{self.ALGOLIA_API}/search?query={query}&tags=story&hitsPerPage=50"
        return await self.fetch_json(url)

    def _extract_company_name(self, title: str, url: str) -> Optional[str]:
        """Extract company name from HN post title."""
        import re
        from urllib.parse import urlparse

        # Show HN pattern: "Show HN: CompanyName - description"
        show_match = re.match(r"(?:Show|Launch)\s+HN:\s+([^–\-\(]+)", title)
        if show_match:
            name = show_match.group(1).strip()
            # Clean up
            name = re.sub(r"\s*[-–].*$", "", name)
            if len(name) > 2 and len(name) < 50:
                return name

        # Try to extract from URL domain
        if url:
            try:
                parsed = urlparse(url)
                domain = parsed.netloc.replace("www.", "")
                # Get main domain name
                parts = domain.split(".")
                if len(parts) >= 2:
                    name = parts[-2].title()
                    if len(name) > 2 and name.lower() not in [
                        "github",
                        "gitlab",
                        "medium",
                        "blog",
                        "docs",
                    ]:
                        return name
            except Exception:
                pass

        return None
