"""Company data enrichment utilities."""

import re
import asyncio
from typing import Optional
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from config import get_settings

settings = get_settings()


async def enrich_company(company_id: str) -> dict:
    """Enrich company data from multiple sources."""
    from db import get_company, upsert_company
    from llm.analyzer import generate_company_embedding

    company = await get_company(company_id)
    if not company:
        return {}

    enriched_data = {}

    # Enrich from website if available
    if company.get("website_url"):
        website_data = await enrich_from_website(company["website_url"])
        enriched_data.update(website_data)

    # Generate embedding if missing
    if not company.get("embedding"):
        embedding = await generate_company_embedding(company)
        enriched_data["embedding"] = embedding

    # Update company with enriched data
    if enriched_data:
        enriched_data["id"] = company_id
        result = await upsert_company({**company, **enriched_data})
        return result

    return company


async def enrich_from_website(url: str) -> dict:
    """Extract company information from website."""
    result = {}

    try:
        async with httpx.AsyncClient(
            timeout=15.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            },
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            html = response.text
    except Exception:
        return result

    soup = BeautifulSoup(html, "lxml")

    # Extract description from meta tags
    description = None
    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc:
        description = meta_desc.get("content", "")

    if not description:
        og_desc = soup.find("meta", attrs={"property": "og:description"})
        if og_desc:
            description = og_desc.get("content", "")

    if description:
        result["description"] = description[:500]

    # Extract logo
    logo_url = None
    og_image = soup.find("meta", attrs={"property": "og:image"})
    if og_image:
        logo_url = og_image.get("content", "")

    if not logo_url:
        favicon = soup.find("link", rel=lambda x: x and "icon" in x.lower() if x else False)
        if favicon:
            logo_url = favicon.get("href", "")

    if logo_url:
        # Make absolute URL if relative
        if logo_url.startswith("/"):
            parsed = urlparse(url)
            logo_url = f"{parsed.scheme}://{parsed.netloc}{logo_url}"
        result["logo_url"] = logo_url

    # Try to find social links
    social_links = {}
    for link in soup.find_all("a", href=True):
        href = link["href"].lower()
        if "linkedin.com/company" in href:
            social_links["linkedin"] = link["href"]
        elif "twitter.com" in href or "x.com" in href:
            social_links["twitter"] = link["href"]
        elif "github.com" in href:
            social_links["github"] = link["href"]

    if social_links:
        result["social_links"] = social_links

    # Try to find team/about page for C-suite
    about_links = soup.find_all(
        "a", href=re.compile(r"(about|team|leadership|company)", re.I)
    )
    if about_links:
        result["_about_page"] = about_links[0].get("href", "")

    # Extract technology indicators from scripts and meta
    tech_stack = []

    # Check for common technologies
    tech_indicators = {
        "react": "React",
        "vue": "Vue.js",
        "angular": "Angular",
        "next": "Next.js",
        "gatsby": "Gatsby",
        "wordpress": "WordPress",
        "shopify": "Shopify",
        "hubspot": "HubSpot",
        "segment": "Segment",
        "intercom": "Intercom",
        "stripe": "Stripe",
        "google-analytics": "Google Analytics",
        "gtag": "Google Tag Manager",
        "mixpanel": "Mixpanel",
        "amplitude": "Amplitude",
    }

    html_lower = html.lower()
    for indicator, tech_name in tech_indicators.items():
        if indicator in html_lower:
            tech_stack.append(tech_name)

    if tech_stack:
        result["tech_stack"] = list(set(tech_stack))

    return result


async def enrich_from_linkedin(linkedin_url: str) -> dict:
    """Extract company information from LinkedIn (limited without API)."""
    # LinkedIn heavily restricts scraping, so this is limited
    # In production, use LinkedIn API with proper authentication

    result = {}

    if not linkedin_url or "linkedin.com/company" not in linkedin_url:
        return result

    # Extract company slug from URL
    match = re.search(r"linkedin\.com/company/([^/]+)", linkedin_url)
    if not match:
        return result

    company_slug = match.group(1)
    result["linkedin_slug"] = company_slug

    # Try to fetch public page (often blocked)
    try:
        async with httpx.AsyncClient(
            timeout=10.0,
            follow_redirects=True,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            },
        ) as client:
            response = await client.get(linkedin_url)
            if response.status_code != 200:
                return result

            soup = BeautifulSoup(response.text, "lxml")

            # Try to get basic info from meta tags
            title = soup.find("title")
            if title:
                result["linkedin_title"] = title.get_text(strip=True)

    except Exception:
        pass

    return result


async def enrich_from_crunchbase(company_name: str) -> dict:
    """Enrich company data from Crunchbase API (requires API key)."""
    result = {}

    api_key = settings.crunchbase_api_key
    if not api_key:
        return result

    # Crunchbase API requires paid access for detailed data
    # This is a placeholder for when API key is available

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            # Search for company
            search_url = f"https://api.crunchbase.com/api/v4/autocompletes?query={company_name}&collection_ids=organizations"
            response = await client.get(
                search_url,
                headers={"X-cb-user-key": api_key},
            )

            if response.status_code != 200:
                return result

            data = response.json()
            entities = data.get("entities", [])

            if not entities:
                return result

            # Get the first (best) match
            org = entities[0]
            org_id = org.get("identifier", {}).get("permalink", "")

            if not org_id:
                return result

            # Fetch full organization details
            org_url = f"https://api.crunchbase.com/api/v4/entities/organizations/{org_id}"
            response = await client.get(
                org_url,
                headers={"X-cb-user-key": api_key},
                params={"field_ids": "short_description,founded_on,num_employees_enum,total_funding,last_funding_type"},
            )

            if response.status_code == 200:
                org_data = response.json().get("properties", {})
                result.update(
                    {
                        "description": org_data.get("short_description"),
                        "founded_year": org_data.get("founded_on", "")[:4]
                        if org_data.get("founded_on")
                        else None,
                        "employee_count": _parse_employee_count(
                            org_data.get("num_employees_enum", "")
                        ),
                        "total_raised": org_data.get("total_funding", {}).get(
                            "value_usd"
                        ),
                        "funding_stage": org_data.get("last_funding_type"),
                    }
                )

    except Exception:
        pass

    return result


def _parse_employee_count(enum_value: str) -> Optional[int]:
    """Parse Crunchbase employee count enum to approximate number."""
    mappings = {
        "c_00001_00010": 5,
        "c_00011_00050": 30,
        "c_00051_00100": 75,
        "c_00101_00250": 175,
        "c_00251_00500": 375,
        "c_00501_01000": 750,
        "c_01001_05000": 3000,
        "c_05001_10000": 7500,
        "c_10001_max": 15000,
    }
    return mappings.get(enum_value)


async def batch_enrich_companies(
    company_ids: list[str],
    max_concurrent: int = 3,
) -> list[dict]:
    """Enrich multiple companies with rate limiting."""
    semaphore = asyncio.Semaphore(max_concurrent)

    async def enrich_with_semaphore(company_id: str):
        async with semaphore:
            result = await enrich_company(company_id)
            await asyncio.sleep(1)  # Rate limiting
            return result

    tasks = [enrich_with_semaphore(cid) for cid in company_ids]
    return await asyncio.gather(*tasks, return_exceptions=True)


async def calculate_arr_estimate(company: dict) -> Optional[int]:
    """
    Estimate ARR based on available signals.

    Uses heuristics based on:
    - Funding amount and stage
    - Employee count
    - News mentions
    """
    # If we already have an ARR estimate, use it
    if company.get("arr_estimate"):
        return company["arr_estimate"]

    # Employee count heuristic (rough: $150K ARR per employee for SaaS)
    employee_count = company.get("employee_count")
    if employee_count:
        # Adjust multiplier by stage
        stage = company.get("funding_stage", "").upper()
        if stage in ["A", "B"]:
            arr_per_employee = 150_000
        elif stage in ["C", "D", "E"]:
            arr_per_employee = 200_000
        else:
            arr_per_employee = 100_000

        estimated = (employee_count * arr_per_employee) // 1_000_000
        return max(1, estimated)

    # Funding amount heuristic
    # Typical: Seed ($1-3M) = <$1M ARR, Series A ($5-15M) = $1-5M ARR
    # Series B ($15-50M) = $5-20M ARR
    last_funding = company.get("last_funding_amount")
    stage = company.get("funding_stage", "").upper()

    if last_funding:
        if stage == "SEED":
            return max(1, last_funding // 5)
        elif stage == "A":
            return max(1, last_funding // 3)
        elif stage == "B":
            return max(5, last_funding // 2)
        elif stage in ["C", "D", "E"]:
            return max(20, last_funding)

    return None
