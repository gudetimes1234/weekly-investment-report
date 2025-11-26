"""UI module for NiceGUI dashboard."""

from .dashboard import create_dashboard
from .company_detail import create_company_detail
from .weekly_report import create_weekly_report
from .admin import create_admin
from .search import create_search_page
from .components import (
    create_header,
    create_sidebar,
    create_company_card,
    create_score_chart,
    create_stat_card,
)

__all__ = [
    "create_dashboard",
    "create_company_detail",
    "create_weekly_report",
    "create_admin",
    "create_search_page",
    "create_header",
    "create_sidebar",
    "create_company_card",
    "create_score_chart",
    "create_stat_card",
]
