"""Admin page for managing scrapers and system settings."""

from datetime import datetime

from nicegui import ui

from .components import (
    create_header,
    create_loading_spinner,
    create_empty_state,
    create_stat_card,
)


async def create_admin():
    """Create the admin page."""
    create_header()

    with ui.column().classes("w-full max-w-6xl mx-auto p-4"):
        ui.label("Admin Panel").classes("text-2xl font-bold text-gray-800 mb-6")

        # Tabs for different admin sections
        with ui.tabs().classes("w-full") as tabs:
            scrapers_tab = ui.tab("Scrapers")
            analysis_tab = ui.tab("AI Analysis")
            data_tab = ui.tab("Data Management")
            settings_tab = ui.tab("Settings")

        with ui.tab_panels(tabs, value=scrapers_tab).classes("w-full"):
            with ui.tab_panel(scrapers_tab):
                await create_scrapers_panel()

            with ui.tab_panel(analysis_tab):
                await create_analysis_panel()

            with ui.tab_panel(data_tab):
                await create_data_panel()

            with ui.tab_panel(settings_tab):
                await create_settings_panel()


async def create_scrapers_panel():
    """Create the scrapers management panel."""
    from scrapers import SCRAPERS
    from db import get_scrape_logs

    with ui.column().classes("w-full"):
        ui.label("Scraper Management").classes("text-xl font-semibold mb-4")

        # Scraper cards
        with ui.row().classes("w-full gap-4 flex-wrap"):
            for name, scraper_class in SCRAPERS.items():
                await create_scraper_card(name)

        # Recent scrape logs
        ui.label("Recent Scrape Logs").classes("text-xl font-semibold mt-8 mb-4")

        logs_container = ui.column().classes("w-full")

        try:
            logs = await get_scrape_logs(limit=20)
        except Exception:
            logs = []

        if not logs:
            with logs_container:
                create_empty_state("No scrape logs yet")
        else:
            with logs_container:
                with ui.table(
                    columns=[
                        {"name": "source", "label": "Source", "field": "source"},
                        {"name": "status", "label": "Status", "field": "status"},
                        {"name": "found", "label": "Found", "field": "items_found"},
                        {"name": "new", "label": "New", "field": "items_new"},
                        {"name": "started", "label": "Started", "field": "started_at"},
                    ],
                    rows=[
                        {
                            "source": log.get("source", "unknown"),
                            "status": log.get("status", "unknown"),
                            "items_found": log.get("items_found", 0),
                            "items_new": log.get("items_new", 0),
                            "started_at": log.get("started_at", "")[:19],
                        }
                        for log in logs
                    ],
                ).classes("w-full"):
                    pass


async def create_scraper_card(scraper_name: str):
    """Create a card for a single scraper."""
    from db import get_scrape_logs

    with ui.card().classes("p-4 w-64"):
        ui.label(scraper_name.title()).classes("text-lg font-semibold")

        # Get last run info
        try:
            logs = await get_scrape_logs(source=scraper_name, limit=1)
            if logs:
                last_run = logs[0]
                status = last_run.get("status", "unknown")
                status_color = (
                    "text-green-600"
                    if status == "success"
                    else "text-red-600" if status == "failed" else "text-yellow-600"
                )

                ui.label(f"Last: {last_run.get('started_at', 'Never')[:10]}").classes(
                    "text-sm text-gray-500"
                )
                ui.label(f"Status: {status}").classes(f"text-sm {status_color}")
                ui.label(
                    f"Items: {last_run.get('items_found', 0)} found, {last_run.get('items_new', 0)} new"
                ).classes("text-sm text-gray-500")
            else:
                ui.label("Never run").classes("text-sm text-gray-400")
        except Exception:
            ui.label("Status unknown").classes("text-sm text-gray-400")

        # Run button
        async def run_scraper():
            from scrapers import get_scraper

            ui.notify(f"Starting {scraper_name} scraper...", type="info")

            try:
                scraper = get_scraper(scraper_name)
                if scraper:
                    result = await scraper.run()
                    log = result.get("log", {})
                    ui.notify(
                        f"{scraper_name}: Found {log.get('items_found', 0)}, New {log.get('items_new', 0)}",
                        type="positive",
                    )
                else:
                    ui.notify(f"Scraper {scraper_name} not found", type="negative")
            except Exception as e:
                ui.notify(f"Error: {str(e)}", type="negative")

        ui.button("Run Now", on_click=run_scraper).classes(
            "mt-2 bg-blue-500 text-white w-full"
        )


async def create_analysis_panel():
    """Create the AI analysis management panel."""
    from db import get_top_companies

    with ui.column().classes("w-full"):
        ui.label("AI Analysis Management").classes("text-xl font-semibold mb-4")

        # LLM status
        with ui.card().classes("w-full p-4 mb-4"):
            ui.label("Ollama Status").classes("text-lg font-semibold mb-2")

            from llm.client import llm_client

            try:
                is_available = llm_client.check_model_available()
                if is_available:
                    ui.label("Connected").classes("text-green-600")
                    ui.label(f"Model: {llm_client.model}").classes("text-sm text-gray-500")
                else:
                    ui.label("Model not available").classes("text-red-600")
                    ui.label(
                        f"Please run: ollama pull {llm_client.model}"
                    ).classes("text-sm text-gray-500")
            except Exception as e:
                ui.label("Connection error").classes("text-red-600")
                ui.label(str(e)).classes("text-sm text-gray-500")

        # Batch analysis
        with ui.card().classes("w-full p-4"):
            ui.label("Batch Analysis").classes("text-lg font-semibold mb-2")

            with ui.row().classes("gap-4 items-end"):
                batch_size = ui.number(
                    label="Batch Size", value=10, min=1, max=50
                ).classes("w-32")

                only_unanalyzed = ui.checkbox("Only unanalyzed", value=True)

            async def run_batch_analysis():
                from llm.analyzer import batch_analyze_companies
                from db import get_top_companies

                ui.notify("Starting batch analysis...", type="info")

                try:
                    companies = await get_top_companies(limit=int(batch_size.value))

                    # Filter to unanalyzed if checkbox is checked
                    if only_unanalyzed.value:
                        company_ids = [
                            c.get("companies", {}).get("id")
                            for c in companies
                            if not c.get("companies", {}).get("llm_analyzed_at")
                        ]
                    else:
                        company_ids = [
                            c.get("companies", {}).get("id") for c in companies
                        ]

                    if not company_ids:
                        ui.notify("No companies to analyze", type="warning")
                        return

                    results = await batch_analyze_companies(company_ids)
                    success_count = sum(1 for r in results if r and not isinstance(r, Exception))
                    ui.notify(
                        f"Analyzed {success_count}/{len(company_ids)} companies",
                        type="positive",
                    )
                except Exception as e:
                    ui.notify(f"Error: {str(e)}", type="negative")

            ui.button("Run Batch Analysis", on_click=run_batch_analysis).classes(
                "mt-4 bg-purple-500 text-white"
            )


async def create_data_panel():
    """Create the data management panel."""
    from db import get_dashboard_stats, get_category_breakdown

    with ui.column().classes("w-full"):
        ui.label("Data Management").classes("text-xl font-semibold mb-4")

        # Stats overview
        with ui.row().classes("gap-4 mb-6"):
            try:
                stats = await get_dashboard_stats()
                create_stat_card("Companies", stats.get("total_companies", 0))
                create_stat_card("Target ARR", stats.get("target_companies", 0))
                create_stat_card("Mentions", stats.get("recent_mentions", 0))
            except Exception:
                ui.label("Unable to load stats").classes("text-gray-500")

        # Category breakdown
        with ui.card().classes("w-full p-4 mb-4"):
            ui.label("Category Distribution").classes("text-lg font-semibold mb-4")

            try:
                categories = await get_category_breakdown()
                if categories:
                    chart_data = {
                        "chart": {"type": "pie", "height": 300},
                        "series": [c["count"] for c in categories[:10]],
                        "labels": [c["category"] for c in categories[:10]],
                    }
                    ui.echart(chart_data)
                else:
                    create_empty_state("No category data")
            except Exception:
                create_empty_state("Unable to load categories")

        # Deduplication
        with ui.card().classes("w-full p-4"):
            ui.label("Data Cleanup").classes("text-lg font-semibold mb-2")

            with ui.row().classes("gap-4"):
                async def find_duplicates():
                    from utils.dedup import batch_deduplicate
                    from db import get_top_companies

                    ui.notify("Finding duplicates...", type="info")

                    try:
                        companies = await get_top_companies(limit=100)
                        company_ids = [
                            c.get("companies", {}).get("id") for c in companies
                        ]

                        clusters = await batch_deduplicate(company_ids)
                        ui.notify(
                            f"Found {len(clusters)} duplicate clusters",
                            type="info" if clusters else "positive",
                        )
                    except Exception as e:
                        ui.notify(f"Error: {str(e)}", type="negative")

                ui.button("Find Duplicates", on_click=find_duplicates).props(
                    "outline"
                )

                async def refresh_embeddings():
                    from llm.analyzer import generate_company_embedding
                    from db import get_top_companies, update_company_embedding

                    ui.notify("Refreshing embeddings...", type="info")

                    try:
                        companies = await get_top_companies(limit=50)
                        count = 0

                        for item in companies:
                            company = item.get("companies", {})
                            if not company.get("embedding"):
                                embedding = await generate_company_embedding(company)
                                await update_company_embedding(
                                    company["id"], embedding
                                )
                                count += 1

                        ui.notify(f"Generated {count} embeddings", type="positive")
                    except Exception as e:
                        ui.notify(f"Error: {str(e)}", type="negative")

                ui.button("Refresh Embeddings", on_click=refresh_embeddings).props(
                    "outline"
                )


async def create_settings_panel():
    """Create the settings panel."""
    from config import get_settings

    settings = get_settings()

    with ui.column().classes("w-full"):
        ui.label("Settings").classes("text-xl font-semibold mb-4")

        # Scraper settings
        with ui.card().classes("w-full p-4 mb-4"):
            ui.label("Scraper Settings").classes("text-lg font-semibold mb-4")

            with ui.row().classes("gap-4"):
                ui.number(
                    label="Min Delay (s)",
                    value=settings.scraper_min_delay,
                ).classes("w-32").props("readonly")

                ui.number(
                    label="Max Delay (s)",
                    value=settings.scraper_max_delay,
                ).classes("w-32").props("readonly")

                ui.number(
                    label="Max Retries",
                    value=settings.scraper_max_retries,
                ).classes("w-32").props("readonly")

        # LLM settings
        with ui.card().classes("w-full p-4 mb-4"):
            ui.label("LLM Settings").classes("text-lg font-semibold mb-4")

            ui.input(
                label="Ollama Host",
                value=settings.ollama_host,
            ).classes("w-64").props("readonly")

            ui.input(
                label="Model",
                value=settings.ollama_model,
            ).classes("w-64").props("readonly")

        # API Keys status
        with ui.card().classes("w-full p-4"):
            ui.label("API Keys").classes("text-lg font-semibold mb-4")

            keys = [
                ("Supabase", bool(settings.supabase_url)),
                ("Crunchbase", bool(settings.crunchbase_api_key)),
                ("LinkedIn", bool(settings.linkedin_api_key)),
                ("Slack Webhook", bool(settings.slack_webhook_url)),
            ]

            for name, is_set in keys:
                with ui.row().classes("items-center gap-2"):
                    icon = "check_circle" if is_set else "cancel"
                    color = "text-green-500" if is_set else "text-red-500"
                    ui.icon(icon).classes(color)
                    ui.label(name).classes("text-gray-600")
