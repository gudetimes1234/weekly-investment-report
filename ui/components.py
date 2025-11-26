"""Reusable UI components."""

from nicegui import ui


def create_header():
    """Create the application header."""
    with ui.header().classes("bg-blue-900 text-white"):
        with ui.row().classes("w-full items-center justify-between px-4"):
            with ui.row().classes("items-center gap-4"):
                ui.label("ICONIQ Startup Intelligence").classes("text-xl font-bold")

            with ui.row().classes("items-center gap-4"):
                ui.link("Dashboard", "/").classes("text-white hover:text-blue-200")
                ui.link("Search", "/search").classes("text-white hover:text-blue-200")
                ui.link("Weekly Report", "/weekly-report").classes(
                    "text-white hover:text-blue-200"
                )
                ui.link("Admin", "/admin").classes("text-white hover:text-blue-200")


def create_sidebar(active: str = "dashboard"):
    """Create the navigation sidebar."""
    with ui.left_drawer().classes("bg-gray-100"):
        ui.label("Navigation").classes("text-lg font-bold mb-4")

        items = [
            ("Dashboard", "/", "dashboard"),
            ("Search", "/search", "search"),
            ("Weekly Report", "/weekly-report", "report"),
            ("Admin", "/admin", "admin"),
        ]

        for label, href, key in items:
            classes = "p-2 rounded w-full text-left "
            if key == active:
                classes += "bg-blue-100 text-blue-700 font-semibold"
            else:
                classes += "hover:bg-gray-200"

            with ui.link(target=href).classes("no-underline"):
                ui.button(label).classes(classes).props("flat")


def create_stat_card(title: str, value: str | int, subtitle: str = "", icon: str = ""):
    """Create a statistics card."""
    with ui.card().classes("p-4 min-w-48"):
        with ui.row().classes("items-center gap-2"):
            if icon:
                ui.icon(icon).classes("text-2xl text-blue-500")
            ui.label(title).classes("text-gray-600 text-sm")

        ui.label(str(value)).classes("text-3xl font-bold text-gray-800 my-2")

        if subtitle:
            ui.label(subtitle).classes("text-gray-500 text-xs")


def create_company_card(company: dict, show_score: bool = True):
    """Create a company card component."""
    with ui.card().classes("p-4 hover:shadow-lg transition-shadow cursor-pointer"):
        with ui.row().classes("items-start gap-4"):
            # Logo
            if company.get("logo_url"):
                ui.image(company["logo_url"]).classes("w-12 h-12 rounded")
            else:
                ui.avatar(company.get("name", "?")[0].upper()).classes(
                    "bg-blue-500 text-white"
                )

            with ui.column().classes("flex-grow"):
                # Name and category
                with ui.row().classes("items-center gap-2"):
                    ui.link(
                        company.get("name", "Unknown"),
                        f"/company/{company.get('id', '')}",
                    ).classes("text-lg font-semibold text-blue-600 hover:underline")

                    if company.get("funding_stage"):
                        ui.badge(company["funding_stage"]).classes(
                            "bg-green-100 text-green-700"
                        )

                # Category
                if company.get("category"):
                    ui.label(company["category"]).classes("text-gray-500 text-sm")

                # Summary
                if company.get("llm_summary"):
                    ui.label(company["llm_summary"][:150] + "...").classes(
                        "text-gray-600 text-sm mt-2"
                    )

                # Metrics row
                with ui.row().classes("mt-2 gap-4"):
                    if company.get("arr_estimate"):
                        ui.label(f"ARR: ${company['arr_estimate']}M").classes(
                            "text-sm font-medium"
                        )
                    if company.get("employee_count"):
                        ui.label(f"Employees: {company['employee_count']}").classes(
                            "text-sm text-gray-500"
                        )
                    if company.get("headquarters"):
                        ui.label(company["headquarters"]).classes(
                            "text-sm text-gray-500"
                        )

        # Score section
        if show_score and company.get("final_weight"):
            with ui.row().classes("mt-4 items-center justify-between border-t pt-4"):
                ui.label("Investment Score").classes("text-gray-500 text-sm")

                score = company["final_weight"]
                color = (
                    "text-green-600"
                    if score >= 70
                    else "text-yellow-600" if score >= 50 else "text-gray-600"
                )
                ui.label(f"{score:.1f}").classes(f"text-2xl font-bold {color}")


def create_score_chart(scores: list[dict]):
    """Create a score history chart."""
    if not scores:
        ui.label("No score history available").classes("text-gray-500")
        return

    # Prepare data for chart
    dates = [s.get("score_date", "") for s in reversed(scores)]
    weights = [s.get("final_weight", 0) for s in reversed(scores)]

    chart_options = {
        "chart": {"type": "line", "height": 250},
        "series": [{"name": "Score", "data": weights}],
        "xaxis": {"categories": dates, "labels": {"rotate": -45}},
        "yaxis": {"min": 0, "max": 100, "title": {"text": "Weight Score"}},
        "stroke": {"curve": "smooth", "width": 2},
        "colors": ["#3B82F6"],
        "markers": {"size": 4},
    }

    ui.echart(chart_options).classes("w-full")


def create_factor_breakdown(factors: dict):
    """Create a factor breakdown visualization."""
    if not factors:
        ui.label("No factor data available").classes("text-gray-500")
        return

    with ui.card().classes("p-4"):
        ui.label("Score Breakdown").classes("text-lg font-semibold mb-4")

        factor_labels = {
            "arr": "ARR Score",
            "funding_recency": "Funding Recency",
            "data_quality": "Data Quality",
            "mentions_momentum": "News Momentum",
            "iconiq_fit": "ICONIQ Fit",
            "llm_market": "Market Opportunity",
            "llm_team": "Team Quality",
            "llm_product": "Product Differentiation",
            "llm_traction": "Traction Signals",
            "llm_risk": "Risk Level",
            "llm_iconiq_fit": "ICONIQ Fit (LLM)",
        }

        for key, label in factor_labels.items():
            if key in factors:
                value = factors[key]
                if value is not None:
                    with ui.row().classes("items-center gap-2 mb-2"):
                        ui.label(label).classes("w-40 text-sm text-gray-600")
                        ui.linear_progress(
                            value=value / 100 if value <= 100 else value / 25,
                            show_value=False,
                        ).classes("flex-grow")
                        ui.label(f"{value:.1f}").classes("w-12 text-right text-sm")


def create_mention_card(mention: dict):
    """Create a mention/news card."""
    with ui.card().classes("p-3 mb-2"):
        with ui.row().classes("items-start gap-2"):
            # Source badge
            source = mention.get("source", "unknown")
            ui.badge(source).classes("bg-gray-100 text-gray-600")

            # Type badge
            mention_type = mention.get("mention_type", "other")
            type_colors = {
                "funding": "bg-green-100 text-green-700",
                "product": "bg-blue-100 text-blue-700",
                "hiring": "bg-purple-100 text-purple-700",
                "partnership": "bg-yellow-100 text-yellow-700",
            }
            ui.badge(mention_type).classes(
                type_colors.get(mention_type, "bg-gray-100 text-gray-600")
            )

        # Headline
        headline = mention.get("headline", "No headline")
        url = mention.get("url", "#")
        ui.link(headline, url, new_tab=True).classes(
            "text-blue-600 hover:underline font-medium"
        )

        # Date and snippet
        with ui.row().classes("items-center gap-4 mt-2"):
            if mention.get("published_at"):
                date_str = mention["published_at"][:10]
                ui.label(date_str).classes("text-xs text-gray-400")

            if mention.get("importance"):
                ui.label(f"Importance: {mention['importance']:.2f}").classes(
                    "text-xs text-gray-400"
                )

        if mention.get("snippet"):
            ui.label(mention["snippet"][:200] + "...").classes(
                "text-sm text-gray-500 mt-2"
            )


def create_loading_spinner(message: str = "Loading..."):
    """Create a loading spinner with message."""
    with ui.column().classes("items-center justify-center p-8"):
        ui.spinner("dots", size="lg")
        ui.label(message).classes("text-gray-500 mt-2")


def create_empty_state(message: str, icon: str = "inbox"):
    """Create an empty state placeholder."""
    with ui.column().classes("items-center justify-center p-8"):
        ui.icon(icon).classes("text-6xl text-gray-300")
        ui.label(message).classes("text-gray-500 mt-2")


def create_filter_row(
    categories: list[str],
    stages: list[str],
    on_filter_change: callable,
):
    """Create a filter row for company lists."""
    with ui.row().classes("items-center gap-4 p-4 bg-gray-50 rounded"):
        ui.label("Filters:").classes("font-medium")

        category_select = ui.select(
            ["All Categories"] + categories,
            value="All Categories",
            label="Category",
        ).classes("w-48")

        stage_select = ui.select(
            ["All Stages"] + stages,
            value="All Stages",
            label="Stage",
        ).classes("w-32")

        min_weight = ui.number(label="Min Weight", value=0, min=0, max=100).classes(
            "w-32"
        )

        def apply_filters():
            on_filter_change(
                category=None
                if category_select.value == "All Categories"
                else category_select.value,
                stage=None
                if stage_select.value == "All Stages"
                else stage_select.value,
                min_weight=min_weight.value or 0,
            )

        ui.button("Apply", on_click=apply_filters).classes(
            "bg-blue-500 text-white"
        )
