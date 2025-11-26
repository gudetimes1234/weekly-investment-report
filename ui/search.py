"""Search page with semantic search capabilities."""

from nicegui import ui

from .components import (
    create_header,
    create_company_card,
    create_loading_spinner,
    create_empty_state,
)


async def create_search_page():
    """Create the semantic search page."""
    create_header()

    with ui.column().classes("w-full max-w-4xl mx-auto p-4"):
        ui.label("Search Companies").classes("text-2xl font-bold text-gray-800 mb-2")
        ui.label("Use natural language to find companies").classes(
            "text-gray-500 mb-6"
        )

        # Search input
        with ui.row().classes("w-full gap-4 items-end"):
            search_input = ui.input(
                placeholder="e.g., 'AI companies for enterprise automation' or 'fintech startups with $10M+ ARR'"
            ).classes("flex-grow")

            search_type = ui.select(
                ["Hybrid (Text + Semantic)", "Text Only", "Semantic Only"],
                value="Hybrid (Text + Semantic)",
                label="Search Type",
            ).classes("w-48")

            search_button = ui.button("Search", color="primary").classes(
                "bg-blue-500 text-white px-6"
            )

        # Advanced options (collapsible)
        with ui.expansion("Advanced Options", icon="tune").classes("w-full mt-4"):
            with ui.row().classes("gap-4"):
                category_filter = ui.select(
                    [
                        "All Categories",
                        "AI_ML",
                        "SaaS",
                        "Fintech",
                        "DevTools",
                        "Security",
                        "Healthcare",
                        "E-commerce",
                    ],
                    value="All Categories",
                    label="Category",
                ).classes("w-40")

                stage_filter = ui.select(
                    ["All Stages", "Seed", "A", "B", "C", "D"],
                    value="All Stages",
                    label="Stage",
                ).classes("w-32")

                min_arr = ui.number(
                    label="Min ARR ($M)", value=0, min=0, max=1000
                ).classes("w-32")

                results_limit = ui.number(
                    label="Results", value=20, min=5, max=100
                ).classes("w-24")

        # Results container
        results_container = ui.column().classes("w-full mt-6")

        # Search history
        search_history = []

        async def perform_search():
            query = search_input.value
            if not query or len(query) < 2:
                ui.notify("Please enter a search query", type="warning")
                return

            results_container.clear()

            with results_container:
                create_loading_spinner("Searching...")

            try:
                # Determine search type
                search_mode = search_type.value
                text_weight = 0.5
                semantic_weight = 0.5

                if search_mode == "Text Only":
                    text_weight = 1.0
                    semantic_weight = 0.0
                elif search_mode == "Semantic Only":
                    text_weight = 0.0
                    semantic_weight = 1.0

                # Generate embedding for semantic search
                from llm.embeddings import embedding_service
                from db import hybrid_search, full_text_search

                if semantic_weight > 0:
                    embedding = embedding_service.embed(query)
                    results = await hybrid_search(
                        query,
                        embedding,
                        limit=int(results_limit.value),
                        text_weight=text_weight,
                        semantic_weight=semantic_weight,
                    )
                else:
                    results = await full_text_search(
                        query, limit=int(results_limit.value)
                    )

            except Exception as e:
                results_container.clear()
                with results_container:
                    create_empty_state(f"Search error: {str(e)}")
                return

            results_container.clear()

            # Add to history
            if query not in search_history:
                search_history.insert(0, query)
                if len(search_history) > 5:
                    search_history.pop()

            if not results:
                with results_container:
                    create_empty_state("No companies found matching your search")
                return

            with results_container:
                # Results count
                ui.label(f"Found {len(results)} companies").classes(
                    "text-gray-500 mb-4"
                )

                # Display results
                for result in results:
                    with ui.card().classes(
                        "w-full p-4 hover:shadow-lg transition-shadow mb-2"
                    ):
                        with ui.row().classes("items-start gap-4"):
                            with ui.column().classes("flex-grow"):
                                with ui.row().classes("items-center gap-2"):
                                    ui.link(
                                        result.get("name", "Unknown"),
                                        f"/company/{result.get('id', '')}",
                                    ).classes(
                                        "text-lg font-semibold text-blue-600 hover:underline"
                                    )

                                if result.get("category"):
                                    ui.badge(result["category"]).classes(
                                        "bg-gray-100 text-gray-600"
                                    )

                                if result.get("description"):
                                    ui.label(
                                        result["description"][:200] + "..."
                                        if len(result.get("description", "")) > 200
                                        else result.get("description", "")
                                    ).classes("text-gray-500 text-sm mt-2")

                            # Relevance scores
                            with ui.column().classes("text-right"):
                                if result.get("combined_rank"):
                                    ui.label(
                                        f"Relevance: {result['combined_rank']:.2f}"
                                    ).classes("text-sm font-medium text-purple-600")

                                if result.get("text_rank") and result.get(
                                    "semantic_rank"
                                ):
                                    ui.label(
                                        f"Text: {result['text_rank']:.2f} | Semantic: {result['semantic_rank']:.2f}"
                                    ).classes("text-xs text-gray-400")

        # Bind search action
        search_button.on_click(perform_search)
        search_input.on("keydown.enter", perform_search)

        # Recent searches section
        with ui.column().classes("w-full mt-8"):
            ui.label("Search Tips").classes("text-lg font-semibold text-gray-700")

            tips = [
                "Use natural language: 'AI companies building automation tools'",
                "Combine criteria: 'fintech startups Series A San Francisco'",
                "Be specific: 'developer tools for API management'",
                "Include qualifiers: 'enterprise SaaS high growth'",
            ]

            for tip in tips:
                with ui.row().classes("items-center gap-2"):
                    ui.icon("lightbulb", color="yellow").classes("text-yellow-500")
                    ui.label(tip).classes("text-sm text-gray-600")


async def create_iconiq_similar_search():
    """Create ICONIQ portfolio similarity search."""
    with ui.card().classes("w-full p-4 bg-purple-50"):
        ui.label("Find Similar to ICONIQ Portfolio").classes(
            "text-lg font-semibold text-purple-700 mb-4"
        )

        from db import get_iconiq_portfolio

        try:
            portfolio = await get_iconiq_portfolio()
            portfolio_names = [c.get("name", "") for c in portfolio if c.get("name")]
        except Exception:
            portfolio_names = [
                "Snowflake",
                "Databricks",
                "Figma",
                "Notion",
                "Anthropic",
            ]

        with ui.row().classes("gap-4 items-end"):
            iconiq_select = ui.select(
                portfolio_names,
                label="Select ICONIQ Company",
            ).classes("flex-grow")

            find_button = ui.button("Find Similar").classes(
                "bg-purple-500 text-white"
            )

        results_div = ui.column().classes("w-full mt-4")

        async def find_similar():
            if not iconiq_select.value:
                ui.notify("Please select a company", type="warning")
                return

            results_div.clear()

            with results_div:
                create_loading_spinner("Finding similar companies...")

            try:
                from db import find_iconiq_similar

                results = await find_iconiq_similar(iconiq_select.value, limit=10)
            except Exception as e:
                results_div.clear()
                with results_div:
                    create_empty_state(f"Error: {str(e)}")
                return

            results_div.clear()

            if not results:
                with results_div:
                    create_empty_state("No similar companies found")
                return

            with results_div:
                ui.label(
                    f"Companies similar to {iconiq_select.value}:"
                ).classes("font-medium mb-2")

                for company in results:
                    with ui.row().classes(
                        "items-center justify-between p-2 hover:bg-purple-100 rounded"
                    ):
                        with ui.column():
                            ui.link(
                                company.get("name", "Unknown"),
                                f"/company/{company.get('id', '')}",
                            ).classes("text-purple-600 hover:underline")

                            if company.get("category"):
                                ui.label(company["category"]).classes(
                                    "text-xs text-gray-500"
                                )

                        similarity = company.get("similarity", 0)
                        ui.label(f"{similarity:.0%}").classes(
                            "font-medium text-purple-600"
                        )

        find_button.on_click(find_similar)
