"""Scrapers module for collecting startup data from various sources."""

from .base import AsyncBaseScraper
from .techcrunch import TechCrunchScraper
from .hackernews import HackerNewsScraper
from .producthunt import ProductHuntScraper
from .yc_companies import YCCompaniesScraper
from .venturebeat import VentureBeatScraper
from .sec_edgar import SECEdgarScraper
from .crunchbase import CrunchbaseScraper

# Registry of all scrapers
SCRAPERS = {
    "techcrunch": TechCrunchScraper,
    "hackernews": HackerNewsScraper,
    "producthunt": ProductHuntScraper,
    "yc_companies": YCCompaniesScraper,
    "venturebeat": VentureBeatScraper,
    "sec_edgar": SECEdgarScraper,
    "crunchbase": CrunchbaseScraper,
}


def get_scraper(name: str) -> AsyncBaseScraper | None:
    """Get a scraper instance by name."""
    scraper_class = SCRAPERS.get(name.lower())
    if scraper_class:
        return scraper_class()
    return None


def get_all_scrapers() -> list[AsyncBaseScraper]:
    """Get all scraper instances."""
    return [cls() for cls in SCRAPERS.values()]


__all__ = [
    "AsyncBaseScraper",
    "TechCrunchScraper",
    "HackerNewsScraper",
    "ProductHuntScraper",
    "YCCompaniesScraper",
    "VentureBeatScraper",
    "SECEdgarScraper",
    "CrunchbaseScraper",
    "get_scraper",
    "get_all_scrapers",
    "SCRAPERS",
]
