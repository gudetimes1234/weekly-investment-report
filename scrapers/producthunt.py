"""Product Hunt scraper for new product launches."""

from datetime import datetime
from typing import Optional

from .base import AsyncBaseScraper


class ProductHuntScraper(AsyncBaseScraper):
    """Scraper for Product Hunt launches."""

    # Product Hunt doesn't have a public API, so we scrape the homepage
    BASE_URL = "https://www.producthunt.com"

    def __init__(self):
        super().__init__("producthunt")

    async def scrape(self) -> list[dict]:
        """Scrape Product Hunt for new launches."""
        from db import check_mention_exists, insert_mention, get_company_by_name, upsert_company

        results = []

        # Fetch homepage
        soup, _ = await self.fetch(self.BASE_URL, cache=True)
        if not soup:
            return results

        # Find product cards
        # Note: PH uses dynamic loading, so we might only get initial products
        products = soup.find_all("div", {"data-test": "post-item"})

        if not products:
            # Try alternative selectors
            products = soup.find_all("article")

        self.items_found = len(products)

        for product in products[:30]:  # Limit to top 30
            try:
                # Extract product info
                name_elem = product.find("h3") or product.find("a", class_="title")
                if not name_elem:
                    continue

                name = name_elem.get_text(strip=True)
                if not name:
                    continue

                # Get link
                link_elem = product.find("a", href=True)
                url = ""
                if link_elem:
                    href = link_elem.get("href", "")
                    url = f"{self.BASE_URL}{href}" if href.startswith("/") else href

                # Skip if already exists
                if url and await check_mention_exists(url):
                    continue

                # Get description
                desc_elem = product.find("p") or product.find(
                    "div", class_="tagline"
                )
                description = desc_elem.get_text(strip=True) if desc_elem else ""

                # Get upvotes
                upvote_elem = product.find("button") or product.find(
                    class_=lambda x: x and "upvote" in x.lower() if x else False
                )
                upvotes = 0
                if upvote_elem:
                    try:
                        upvotes = int(
                            "".join(filter(str.isdigit, upvote_elem.get_text()))
                        )
                    except ValueError:
                        pass

                # Importance based on upvotes
                importance = min(1.0, upvotes / 1000) if upvotes else 0.1

                # Create or get company
                company_id = None
                company = await get_company_by_name(name)
                if company:
                    company_id = company["id"]
                else:
                    new_company = await upsert_company(
                        {
                            "name": name,
                            "normalized_name": self.normalize_company_name(name),
                            "description": description,
                        }
                    )
                    if new_company:
                        company_id = new_company["id"]
                        self.items_new += 1

                # Insert mention
                mention_data = {
                    "company_id": company_id,
                    "source": self.name,
                    "headline": f"{name} launched on Product Hunt",
                    "url": url or f"{self.BASE_URL}/posts/{self.normalize_company_name(name)}",
                    "published_at": datetime.utcnow().isoformat(),
                    "mention_type": "product",
                    "importance": importance,
                    "snippet": description,
                    "llm_extracted_data": {
                        "upvotes": upvotes,
                    },
                }

                await insert_mention(mention_data)
                results.append(mention_data)

            except Exception as e:
                self.errors.append({"product": str(product)[:100], "error": str(e)})

        return results
