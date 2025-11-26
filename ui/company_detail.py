"""Company detail page."""

from nicegui import ui

from .components import (
    create_header,
    create_score_chart,
    create_factor_breakdown,
    create_mention_card,
    create_loading_spinner,
    create_empty_state,
)


async def create_company_detail(company_id: str):
    """Create the company detail page."""
    from db import get_company_with_history, find_similar_companies_by_id

    create_header()

    with ui.column().classes("w-full max-w-6xl mx-auto p-4"):
        # Loading state
        loading = ui.column().classes("w-full")
        with loading:
            create_loading_spinner("Loading company details...")

        try:
            data = await get_company_with_history(company_id)
            company = data.get("company", {})
            scores = data.get("scores", [])
            mentions = data.get("mentions", [])
        except Exception as e:
            loading.clear()
            with loading:
                create_empty_state(f"Error loading company: {str(e)}")
            return

        loading.clear()

        if not company:
            with loading:
                create_empty_state("Company not found")
            return

        # Company header
        with ui.row().classes("w-full items-start gap-6 mb-6"):
            # Logo
            if company.get("logo_url"):
                ui.image(company["logo_url"]).classes("w-24 h-24 rounded-lg")
            else:
                ui.avatar(company.get("name", "?")[0].upper(), size="xl").classes(
                    "bg-blue-500 text-white"
                )

            with ui.column().classes("flex-grow"):
                with ui.row().classes("items-center gap-4"):
                    ui.label(company.get("name", "Unknown")).classes(
                        "text-3xl font-bold text-gray-800"
                    )

                    if company.get("funding_stage"):
                        ui.badge(f"Series {company['funding_stage']}").classes(
                            "bg-green-100 text-green-700 text-lg px-3 py-1"
                        )

                if company.get("category"):
                    ui.label(company["category"]).classes("text-lg text-gray-500")

                if company.get("description"):
                    ui.label(company["description"]).classes("text-gray-600 mt-2")

                # Quick stats
                with ui.row().classes("gap-6 mt-4"):
                    if company.get("arr_estimate"):
                        with ui.column():
                            ui.label("Est. ARR").classes("text-xs text-gray-400")
                            ui.label(f"${company['arr_estimate']}M").classes(
                                "text-xl font-bold text-green-600"
                            )

                    if company.get("employee_count"):
                        with ui.column():
                            ui.label("Employees").classes("text-xs text-gray-400")
                            ui.label(str(company["employee_count"])).classes(
                                "text-xl font-bold"
                            )

                    if company.get("total_raised"):
                        with ui.column():
                            ui.label("Total Raised").classes("text-xs text-gray-400")
                            ui.label(f"${company['total_raised']}M").classes(
                                "text-xl font-bold"
                            )

                    if company.get("headquarters"):
                        with ui.column():
                            ui.label("HQ").classes("text-xs text-gray-400")
                            ui.label(company["headquarters"]).classes("text-xl")

            # Actions
            with ui.column().classes("gap-2"):
                if company.get("website_url"):
                    ui.button(
                        "Visit Website",
                        on_click=lambda: ui.open(company["website_url"], new_tab=True),
                    ).classes("bg-blue-500 text-white")

                ui.button(
                    "Analyze with AI",
                    on_click=lambda: trigger_analysis(company_id),
                ).classes("bg-purple-500 text-white")

        # Main content tabs
        with ui.tabs().classes("w-full") as tabs:
            overview_tab = ui.tab("Overview")
            analysis_tab = ui.tab("AI Analysis")
            news_tab = ui.tab("News & Mentions")
            similar_tab = ui.tab("Similar Companies")

        with ui.tab_panels(tabs, value=overview_tab).classes("w-full"):
            # Overview panel
            with ui.tab_panel(overview_tab):
                await create_overview_panel(company, scores)

            # AI Analysis panel
            with ui.tab_panel(analysis_tab):
                await create_analysis_panel(company)

            # News panel
            with ui.tab_panel(news_tab):
                await create_news_panel(mentions)

            # Similar companies panel
            with ui.tab_panel(similar_tab):
                await create_similar_panel(company_id)


async def create_overview_panel(company: dict, scores: list):
    """Create the overview panel."""
    with ui.row().classes("w-full gap-6"):
        # Score history chart
        with ui.card().classes("flex-grow p-4"):
            ui.label("Score History").classes("text-lg font-semibold mb-4")
            create_score_chart(scores)

        # Factor breakdown
        with ui.card().classes("w-80 p-4"):
            if scores and scores[0].get("factors"):
                create_factor_breakdown(scores[0]["factors"])
            else:
                create_empty_state("No factor data", "analytics")

    # Additional info cards
    with ui.row().classes("w-full gap-4 mt-4"):
        # Investors
        if company.get("investors"):
            with ui.card().classes("flex-1 p-4"):
                ui.label("Investors").classes("text-lg font-semibold mb-2")
                investors = company["investors"]
                if isinstance(investors, list):
                    for inv in investors[:10]:
                        ui.chip(inv).classes("mr-1 mb-1")

        # Customers
        if company.get("customers"):
            with ui.card().classes("flex-1 p-4"):
                ui.label("Known Customers").classes("text-lg font-semibold mb-2")
                customers = company["customers"]
                if isinstance(customers, list):
                    for cust in customers[:10]:
                        ui.chip(cust).classes("mr-1 mb-1")

        # C-Suite
        if company.get("c_suite"):
            with ui.card().classes("flex-1 p-4"):
                ui.label("Leadership").classes("text-lg font-semibold mb-2")
                c_suite = company["c_suite"]
                if isinstance(c_suite, list):
                    for exec_info in c_suite[:5]:
                        if isinstance(exec_info, dict):
                            ui.label(
                                f"{exec_info.get('name', 'Unknown')} - {exec_info.get('title', 'Unknown')}"
                            ).classes("text-sm")

    # ICONIQ similarity
    if company.get("iconiq_similar_to"):
        with ui.card().classes("w-full p-4 mt-4 bg-purple-50"):
            with ui.row().classes("items-center gap-4"):
                ui.icon("auto_awesome").classes("text-purple-500 text-2xl")
                ui.label("ICONIQ Portfolio Match").classes("text-lg font-semibold")

            ui.label(
                f"Similar to: {company['iconiq_similar_to']} "
                f"(Similarity: {company.get('iconiq_similarity_score', 0):.0%})"
            ).classes("mt-2")


async def create_analysis_panel(company: dict):
    """Create the AI analysis panel."""
    with ui.column().classes("w-full gap-4"):
        if company.get("llm_analyzed_at"):
            ui.label(
                f"Last analyzed: {company['llm_analyzed_at'][:10]}"
            ).classes("text-sm text-gray-400")

        # Summary
        if company.get("llm_summary"):
            with ui.card().classes("w-full p-4"):
                ui.label("Summary").classes("text-lg font-semibold mb-2")
                ui.label(company["llm_summary"]).classes("text-gray-600")

        # Investment thesis
        if company.get("llm_investment_thesis"):
            with ui.card().classes("w-full p-4 bg-green-50"):
                ui.label("Investment Thesis").classes(
                    "text-lg font-semibold mb-2 text-green-700"
                )
                ui.label(company["llm_investment_thesis"]).classes("text-gray-700")

        # Risks
        if company.get("llm_risks"):
            with ui.card().classes("w-full p-4 bg-red-50"):
                ui.label("Key Risks").classes(
                    "text-lg font-semibold mb-2 text-red-700"
                )
                ui.label(company["llm_risks"]).classes("text-gray-700")

        # Score reasoning
        if company.get("llm_score_reasoning"):
            with ui.card().classes("w-full p-4"):
                ui.label("Score Reasoning").classes("text-lg font-semibold mb-2")
                ui.label(company["llm_score_reasoning"]).classes("text-gray-600")

        if not any(
            company.get(k)
            for k in [
                "llm_summary",
                "llm_investment_thesis",
                "llm_risks",
                "llm_score_reasoning",
            ]
        ):
            create_empty_state(
                "No AI analysis available yet. Click 'Analyze with AI' to generate.",
                "psychology",
            )


async def create_news_panel(mentions: list):
    """Create the news panel."""
    if not mentions:
        create_empty_state("No news mentions found", "newspaper")
        return

    ui.label(f"{len(mentions)} mentions found").classes("text-gray-500 mb-4")

    for mention in mentions:
        create_mention_card(mention)


async def create_similar_panel(company_id: str):
    """Create the similar companies panel."""
    from db import find_similar_companies_by_id

    try:
        similar = await find_similar_companies_by_id(company_id, limit=10)
    except Exception:
        similar = []

    if not similar:
        create_empty_state(
            "No similar companies found. Ensure company has an embedding.",
            "search",
        )
        return

    ui.label("Companies with similar profiles").classes("text-gray-500 mb-4")

    with ui.column().classes("w-full gap-2"):
        for company in similar:
            with ui.card().classes("w-full p-3 hover:bg-gray-50"):
                with ui.row().classes("items-center justify-between"):
                    with ui.column():
                        ui.link(
                            company.get("name", "Unknown"),
                            f"/company/{company.get('id', '')}",
                        ).classes("text-blue-600 hover:underline font-medium")

                        if company.get("category"):
                            ui.label(company["category"]).classes(
                                "text-sm text-gray-500"
                            )

                    # Similarity score
                    similarity = company.get("similarity", 0)
                    ui.label(f"{similarity:.0%} similar").classes(
                        "text-sm font-medium text-purple-600"
                    )


async def trigger_analysis(company_id: str):
    """Trigger AI analysis for a company."""
    from llm.analyzer import analyze_company

    ui.notify("Starting AI analysis...", type="info")

    try:
        result = await analyze_company(company_id)
        if result:
            ui.notify("Analysis complete! Refreshing page...", type="positive")
            ui.navigate.reload()
        else:
            ui.notify("Analysis failed. Check logs for details.", type="negative")
    except Exception as e:
        ui.notify(f"Error: {str(e)}", type="negative")
