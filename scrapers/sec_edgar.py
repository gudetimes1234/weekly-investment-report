"""SEC EDGAR scraper for Form D filings (private placements)."""

import re
from datetime import datetime, timedelta
from typing import Optional
from xml.etree import ElementTree

from .base import AsyncBaseScraper


class SECEdgarScraper(AsyncBaseScraper):
    """Scraper for SEC EDGAR Form D filings."""

    BASE_URL = "https://www.sec.gov"
    FORM_D_URL = "https://efts.sec.gov/LATEST/search-index"
    ATOM_FEED = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=D&company=&dateb=&owner=include&count=100&output=atom"

    def __init__(self):
        super().__init__("sec_edgar")

    async def scrape(self) -> list[dict]:
        """Scrape SEC EDGAR for recent Form D filings."""
        from db import get_company_by_name, upsert_company, insert_mention, check_mention_exists

        results = []

        # Fetch recent Form D filings via Atom feed
        entries = await self.fetch_rss(self.ATOM_FEED)
        self.items_found = len(entries)

        for entry in entries:
            try:
                title = entry.get("title", "")
                link = entry.get("link", "")
                updated = entry.get("updated", "")

                # Extract company name from title
                # Format: "D - Company Name (0001234567) (Filer)"
                name_match = re.match(r"D\s*-\s*(.+?)\s*\(", title)
                if not name_match:
                    continue

                company_name = name_match.group(1).strip()

                # Skip if already processed
                if await check_mention_exists(link):
                    continue

                # Parse filing date
                published_at = None
                if updated:
                    try:
                        published_at = datetime.fromisoformat(
                            updated.replace("Z", "+00:00")
                        ).isoformat()
                    except ValueError:
                        pass

                # Fetch the filing detail to get more info
                filing_data = await self._parse_form_d(link)

                if not filing_data:
                    filing_data = {}

                # Create or get company
                company = await get_company_by_name(company_name)
                if company:
                    company_id = company["id"]
                    self.items_updated += 1
                else:
                    new_company = await upsert_company(
                        {
                            "name": company_name,
                            "normalized_name": self.normalize_company_name(company_name),
                            "headquarters": filing_data.get("state", ""),
                            "funding_stage": self._map_offering_type(
                                filing_data.get("offering_type", "")
                            ),
                            "total_raised": filing_data.get("total_amount"),
                            "last_funding_amount": filing_data.get("amount"),
                            "last_funding_date": published_at[:10] if published_at else None,
                            "category": filing_data.get("industry_group", ""),
                        }
                    )
                    if new_company:
                        company_id = new_company["id"]
                        self.items_new += 1
                    else:
                        continue

                # Insert mention
                mention_data = {
                    "company_id": company_id,
                    "source": self.name,
                    "headline": f"{company_name} filed Form D for ${filing_data.get('amount', 'Unknown')}M offering",
                    "url": link,
                    "published_at": published_at,
                    "mention_type": "funding",
                    "importance": 0.7,  # Form D is a strong funding signal
                    "llm_extracted_data": filing_data,
                }

                await insert_mention(mention_data)
                results.append(mention_data)

            except Exception as e:
                self.errors.append({"entry": entry.get("link", "unknown"), "error": str(e)})

        return results

    async def _parse_form_d(self, filing_url: str) -> Optional[dict]:
        """Parse Form D filing details."""
        soup, _ = await self.fetch(filing_url, cache=False)
        if not soup:
            return None

        result = {}

        # Find the primary document link (XML or HTML)
        doc_links = soup.find_all("a", href=re.compile(r"primary_doc\.xml"))
        if doc_links:
            xml_url = f"{self.BASE_URL}{doc_links[0]['href']}"
            return await self._parse_form_d_xml(xml_url)

        # Fallback: try to extract from HTML
        tables = soup.find_all("table")
        for table in tables:
            text = table.get_text()

            # Look for total offering amount
            amount_match = re.search(r"Total Offering Amount.*?\$([0-9,]+)", text)
            if amount_match:
                try:
                    result["amount"] = int(amount_match.group(1).replace(",", "")) // 1_000_000
                except ValueError:
                    pass

            # Look for industry
            industry_match = re.search(r"Industry Group[:\s]+([A-Za-z\s]+)", text)
            if industry_match:
                result["industry_group"] = industry_match.group(1).strip()

        return result if result else None

    async def _parse_form_d_xml(self, xml_url: str) -> Optional[dict]:
        """Parse Form D XML document."""
        async with self._get_client() as client:
            try:
                response = await client.get(xml_url)
                response.raise_for_status()
                xml_text = response.text
            except Exception:
                return None

        try:
            root = ElementTree.fromstring(xml_text)

            # Namespace handling
            ns = {"": "http://www.sec.gov/edgar/document/formd"}

            result = {}

            # Total offering amount
            amount_elem = root.find(".//totalOfferingAmount", ns) or root.find(
                ".//totalOfferingAmount"
            )
            if amount_elem is not None and amount_elem.text:
                try:
                    result["amount"] = int(float(amount_elem.text)) // 1_000_000
                except ValueError:
                    pass

            # Total amount sold
            sold_elem = root.find(".//totalAmountSold", ns) or root.find(
                ".//totalAmountSold"
            )
            if sold_elem is not None and sold_elem.text:
                try:
                    result["total_amount"] = int(float(sold_elem.text)) // 1_000_000
                except ValueError:
                    pass

            # Industry group
            industry_elem = root.find(".//industryGroup", ns) or root.find(
                ".//industryGroup"
            )
            if industry_elem is not None:
                value = industry_elem.find("value") or industry_elem.find(".//value")
                if value is not None and value.text:
                    result["industry_group"] = value.text

            # State
            state_elem = (
                root.find(".//issuerStateOrCountry", ns)
                or root.find(".//issuerStateOrCountry")
                or root.find(".//stateOrCountry")
            )
            if state_elem is not None and state_elem.text:
                result["state"] = state_elem.text

            return result

        except ElementTree.ParseError:
            return None

    def _get_client(self):
        """Get HTTP client context manager."""
        import httpx

        return httpx.AsyncClient(
            headers=self._get_headers(),
            timeout=20.0,
            follow_redirects=True,
        )

    def _map_offering_type(self, offering_type: str) -> str:
        """Map SEC offering type to funding stage."""
        offering_lower = offering_type.lower()

        if "seed" in offering_lower:
            return "Seed"
        if "series a" in offering_lower:
            return "A"
        if "series b" in offering_lower:
            return "B"
        if "series c" in offering_lower:
            return "C"

        # Default to Seed for early-stage filings
        return "Seed"
