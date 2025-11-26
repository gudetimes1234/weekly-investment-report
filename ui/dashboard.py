"""Main dashboard page."""

from nicegui import ui

from .components import (
    create_header,
    create_stat_card,
    create_company_card,
    create_loading_spinner,
    create_empty_state,
)


async def create_dashboard():
    """Create the main dashboard page."""
    create_header()

    with ui.column().classes("w-full max-w-7xl mx-auto p-4"):
        # Title
        ui.label("Startup Intelligence Dashboard").classes(
            "text-2xl font-bold text-gray-800 mb-6"
        )

        # Stats row
        await create_stats_section()

        # Main content
        with ui.row().classes("w-full gap-6 mt-6"):
            # Top companies
            with ui.column().classes("flex-grow"):
                await create_top_companies_section()

            # Sidebar with rising stars and recent activity
            with ui.column().classes("w-80"):
                await create_rising_stars_section()
                await create_recent_mentions_section()


async def create_stats_section():
    """Create the statistics cards section."""
    from db import get_dashboard_stats

    try:
        stats = await get_dashboard_stats()
    except Exception:
        stats = {
            "total_companies": 0,
            "target_companies": 0,
            "recent_mentions": 0,
            "average_weight": 0,
        }

    with ui.row().classes("w-full gap-4 flex-wrap"):
        create_stat_card(
            "Total Companies",
            stats.get("total_companies", 0),
            "Companies tracked",
            "business",
        )

        create_stat_card(
            "Target Companies",
            stats.get("target_companies", 0),
            "ARR >= $10M",
            "trending_up",
        )

        create_stat_card(
            "Recent Mentions",
            stats.get("recent_mentions", 0),
            "Last 7 days",
            "newspaper",
        )

        create_stat_card(
            "Avg Score",
            f"{stats.get('average_weight', 0):.1f}",
            "Investment weight",
            "score",
        )


async def create_top_companies_section():
    """Create the top companies section."""
    from db import get_top_companies

    with ui.card().classes("w-full p-4"):
        with ui.row().classes("items-center justify-between mb-4"):
            ui.label("Top Scoring Companies").classes("text-xl font-semibold")

            with ui.row().classes("gap-2"):
                # Quick filters
                ui.button("All", on_click=lambda: load_companies()).props("flat")
                ui.button("AI/ML", on_click=lambda: load_companies(category="AI_ML")).props("flat")
                ui.button("SaaS", on_click=lambda: load_companies(category="SaaS")).props("flat")
                ui.button("Fintech", on_click=lambda: load_companies(category="Fintech")).props("flat")

        # Companies container
        companies_container = ui.column().classes("w-full")

        async def load_companies(category: str = None, stage: str = None, min_weight: float = 0):
            companies_container.clear()

            with companies_container:
                create_loading_spinner("Loading companies...")

            try:
                companies = await get_top_companies(
                    limit=20,
                    category=category,
                    stage=stage,
                    min_weight=min_weight,
                )
            except Exception as e:
                companies_container.clear()
                with companies_container:
                    create_empty_state(f"Error loading companies: {str(e)}")
                return

            companies_container.clear()

            if not companies:
                with companies_container:
                    create_empty_state("No companies found matching criteria")
                return

            with companies_container:
                for item in companies:
                    # Flatten the nested structure
                    company = item.get("companies", {})
                    company["final_weight"] = item.get("final_weight", 0)
                    company["trend_multiplier"] = item.get("trend_multiplier", 1.0)

                    create_company_card(company)

        # Initial load
        await load_companies()


async def create_rising_stars_section():
    """Create the rising stars section."""
    from db import get_top_companies

    with ui.card().classes("w-full p-4 mb-4"):
        ui.label("Rising Stars").classes("text-lg font-semibold mb-4")
        ui.label("Fastest growing scores").classes("text-sm text-gray-500 mb-4")

        try:
            # Get companies with highest trend multipliers
            companies = await get_top_companies(limit=5)

            # Sort by trend multiplier if available
            sorted_companies = sorted(
                companies,
                key=lambda x: x.get("trend_multiplier", 1.0),
                reverse=True,
            )[:5]

            for item in sorted_companies:
                company = item.get("companies", {})
                trend = item.get("trend_multiplier", 1.0)

                with ui.row().classes("items-center gap-2 p-2 hover:bg-gray-50 rounded"):
                    # Name
                    ui.link(
                        company.get("name", "Unknown")[:20],
                        f"/company/{company.get('id', '')}",
                    ).classes("text-blue-600 hover:underline flex-grow")

                    # Trend indicator
                    if trend > 1.0:
                        color = "text-green-500"
                        icon = "trending_up"
                    else:
                        color = "text-gray-400"
                        icon = "trending_flat"

                    ui.icon(icon).classes(color)
                    ui.label(f"{trend:.2f}x").classes(f"text-sm font-medium {color}")

        except Exception:
            create_empty_state("Unable to load rising stars")


async def create_recent_mentions_section():
    """Create the recent mentions section."""
    from db import get_funding_mentions

    with ui.card().classes("w-full p-4"):
        ui.label("Recent Funding News").classes("text-lg font-semibold mb-4")

        try:
            mentions = await get_funding_mentions(days=7)

            if not mentions:
                create_empty_state("No recent funding news", "rss_feed")
                return

            for mention in mentions[:8]:
                with ui.row().classes(
                    "items-start gap-2 p-2 hover:bg-gray-50 rounded border-b"
                ):
                    with ui.column().classes("flex-grow"):
                        # Company name
                        company = mention.get("companies", {})
                        if company:
                            ui.label(company.get("name", "Unknown")).classes(
                                "text-sm font-medium"
                            )

                        # Headline
                        ui.link(
                            mention.get("headline", "No headline")[:50] + "...",
                            mention.get("url", "#"),
                            new_tab=True,
                        ).classes("text-xs text-gray-500 hover:underline")

                    # Date
                    if mention.get("published_at"):
                        ui.label(mention["published_at"][:10]).classes(
                            "text-xs text-gray-400"
                        )

        except Exception:
            create_empty_state("Unable to load recent mentions")
