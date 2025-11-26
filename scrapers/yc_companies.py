"""Y Combinator companies scraper."""

import re
from datetime import datetime
from typing import Optional

from .base import AsyncBaseScraper


class YCCompaniesScraper(AsyncBaseScraper):
    """Scraper for Y Combinator company directory."""

    BASE_URL = "https://www.ycombinator.com/companies"
    API_URL = "https://45bwzj1sgc-dsn.algolia.net/1/indexes/*/queries"

    def __init__(self):
        super().__init__("yc_companies")

    async def scrape(self) -> list[dict]:
        """Scrape Y Combinator company directory."""
        from db import get_company_by_name, upsert_company

        results = []

        # Fetch YC companies page
        soup, _ = await self.fetch(self.BASE_URL, cache=True)
        if not soup:
            return results

        # Find company cards
        companies = soup.find_all("a", class_=re.compile(r"company", re.I))

        if not companies:
            # Try script tags for JSON data
            scripts = soup.find_all("script", type="application/json")
            for script in scripts:
                try:
                    import json

                    data = json.loads(script.string)
                    if isinstance(data, dict) and "companies" in data:
                        companies = data["companies"]
                        break
                except Exception:
                    continue

        self.items_found = len(companies)

        for item in companies[:100]:  # Limit batch size
            try:
                # Handle both BeautifulSoup elements and dicts
                if isinstance(item, dict):
                    company_data = self._parse_json_company(item)
                else:
                    company_data = self._parse_html_company(item)

                if not company_data or not company_data.get("name"):
                    continue

                # Check if exists
                existing = await get_company_by_name(company_data["name"])
                if existing:
                    self.items_updated += 1
                    continue

                # Add YC-specific info
                company_data["investors"] = ["Y Combinator"]

                # Upsert company
                result = await upsert_company(company_data)
                if result:
                    self.items_new += 1
                    results.append(result)

            except Exception as e:
                self.errors.append({"item": str(item)[:100], "error": str(e)})

        return results

    def _parse_html_company(self, elem) -> Optional[dict]:
        """Parse company data from HTML element."""
        name = elem.get_text(strip=True)
        if not name:
            return None

        href = elem.get("href", "")
        website = ""
        if href and href.startswith("/companies/"):
            website = f"https://www.ycombinator.com{href}"

        # Try to find description in parent or sibling
        parent = elem.parent
        description = ""
        if parent:
            desc_elem = parent.find("p") or parent.find(class_="description")
            if desc_elem:
                description = desc_elem.get_text(strip=True)

        # Try to find batch info
        batch = ""
        batch_elem = parent.find(class_=re.compile(r"batch", re.I)) if parent else None
        if batch_elem:
            batch = batch_elem.get_text(strip=True)

        return {
            "name": name,
            "normalized_name": self.normalize_company_name(name),
            "description": description,
            "website_url": website,
            "arr_source": f"YC {batch}" if batch else "YC",
        }

    def _parse_json_company(self, data: dict) -> Optional[dict]:
        """Parse company data from JSON."""
        name = data.get("name", "")
        if not name:
            return None

        # Map YC stages to funding stages
        stage_map = {
            "Seed": "Seed",
            "Series A": "A",
            "Series B": "B",
            "Series C": "C",
            "Acquired": "Acquired",
            "Public": "Public",
            "Active": "Seed",  # Default active YC companies
        }

        stage = data.get("stage", "")
        funding_stage = stage_map.get(stage, "Seed")

        # Parse batch to estimate founded year
        batch = data.get("batch", "")
        founded_year = None
        if batch:
            year_match = re.search(r"(20\d{2})", batch)
            if year_match:
                founded_year = int(year_match.group(1))

        return {
            "name": name,
            "normalized_name": self.normalize_company_name(name),
            "description": data.get("one_liner", data.get("long_description", "")),
            "website_url": data.get("website", ""),
            "logo_url": data.get("small_logo_thumb_url", ""),
            "founded_year": founded_year,
            "funding_stage": funding_stage,
            "headquarters": data.get("location", ""),
            "category": data.get("industry", ""),
            "subcategory": ", ".join(data.get("subindustry", [])[:3]),
            "employee_count": data.get("team_size"),
            "arr_source": f"YC {batch}",
        }
