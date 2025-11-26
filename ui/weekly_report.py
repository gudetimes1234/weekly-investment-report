"""Weekly report page."""

from datetime import datetime, timedelta

from nicegui import ui

from .components import (
    create_header,
    create_company_card,
    create_loading_spinner,
    create_empty_state,
)


async def create_weekly_report():
    """Create the weekly report page."""
    create_header()

    with ui.column().classes("w-full max-w-5xl mx-auto p-4"):
        # Header
        with ui.row().classes("w-full items-center justify-between mb-6"):
            with ui.column():
                ui.label("Weekly Investment Report").classes(
                    "text-2xl font-bold text-gray-800"
                )
                ui.label("ICONIQ Capital Startup Intelligence").classes(
                    "text-gray-500"
                )

            with ui.row().classes("gap-2"):
                ui.button(
                    "Generate New Report",
                    on_click=generate_new_report,
                ).classes("bg-purple-500 text-white")

                ui.button(
                    "Export PDF",
                    on_click=lambda: ui.notify("PDF export coming soon", type="info"),
                ).props("outline")

        # Report selector
        report_select = ui.select(
            [],
            label="Select Report Week",
        ).classes("w-64 mb-6")

        # Report content container
        report_container = ui.column().classes("w-full")

        # Load available reports
        from db import get_weekly_reports, get_latest_weekly_report

        try:
            reports = await get_weekly_reports(limit=10)
            report_options = {
                f"{r['week_start']} to {r['week_end']}": r["id"]
                for r in reports
            }
            report_select.options = list(report_options.keys())

            if reports:
                report_select.value = list(report_options.keys())[0]
        except Exception:
            reports = []

        async def load_report(report_id: str = None):
            report_container.clear()

            with report_container:
                create_loading_spinner("Loading report...")

            try:
                if report_id:
                    # Load specific report (would need to add this to db.py)
                    report = await get_latest_weekly_report()
                else:
                    report = await get_latest_weekly_report()
            except Exception as e:
                report_container.clear()
                with report_container:
                    create_empty_state(f"Error loading report: {str(e)}")
                return

            report_container.clear()

            if not report:
                with report_container:
                    create_empty_state(
                        "No reports available. Click 'Generate New Report' to create one."
                    )
                return

            with report_container:
                await render_report(report)

        async def render_report(report: dict):
            """Render a weekly report."""
            # Report header
            with ui.card().classes("w-full p-6 bg-gradient-to-r from-blue-500 to-purple-500 text-white mb-6"):
                ui.label(
                    f"Week of {report.get('week_start', 'Unknown')} - {report.get('week_end', 'Unknown')}"
                ).classes("text-xl font-bold")

                ui.label(
                    f"Generated: {report.get('generated_at', 'Unknown')[:10]}"
                ).classes("text-sm opacity-75")

            # Executive Summary (if we have LLM summary)
            if report.get("report_json", {}).get("executive_summary"):
                with ui.card().classes("w-full p-6 mb-6"):
                    ui.label("Executive Summary").classes(
                        "text-xl font-bold mb-4"
                    )
                    ui.markdown(report["report_json"]["executive_summary"])

            # Top Companies Section
            top_companies = report.get("top_companies", [])
            if top_companies:
                with ui.card().classes("w-full p-6 mb-6"):
                    ui.label("Top Scoring Companies This Week").classes(
                        "text-xl font-bold mb-4"
                    )

                    with ui.column().classes("w-full"):
                        for i, company in enumerate(top_companies[:10], 1):
                            await render_top_company(i, company)

            # Rising Stars Section
            rising_stars = report.get("rising_stars", [])
            if rising_stars:
                with ui.card().classes("w-full p-6 mb-6 bg-green-50"):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("trending_up").classes("text-green-600 text-2xl")
                        ui.label("Rising Stars").classes(
                            "text-xl font-bold text-green-700"
                        )

                    ui.label("Companies with fastest growing scores").classes(
                        "text-gray-600 mb-4"
                    )

                    with ui.row().classes("gap-4 flex-wrap"):
                        for company in rising_stars[:5]:
                            with ui.card().classes("p-4 w-48"):
                                ui.link(
                                    company.get("name", "Unknown"),
                                    f"/company/{company.get('id', '')}",
                                ).classes("font-medium text-blue-600")

                                if company.get("trend_multiplier"):
                                    ui.label(
                                        f"{company['trend_multiplier']:.2f}x growth"
                                    ).classes("text-sm text-green-600")

            # ICONIQ Matches Section
            iconiq_matches = report.get("iconiq_matches", [])
            if iconiq_matches:
                with ui.card().classes("w-full p-6 mb-6 bg-purple-50"):
                    with ui.row().classes("items-center gap-2 mb-4"):
                        ui.icon("auto_awesome").classes("text-purple-600 text-2xl")
                        ui.label("ICONIQ Portfolio Matches").classes(
                            "text-xl font-bold text-purple-700"
                        )

                    ui.label(
                        "Companies similar to existing ICONIQ investments"
                    ).classes("text-gray-600 mb-4")

                    for company in iconiq_matches[:10]:
                        with ui.row().classes(
                            "items-center justify-between p-3 hover:bg-purple-100 rounded"
                        ):
                            with ui.column():
                                ui.link(
                                    company.get("name", "Unknown"),
                                    f"/company/{company.get('id', '')}",
                                ).classes("font-medium text-purple-600")

                                if company.get("iconiq_similar_to"):
                                    ui.label(
                                        f"Similar to: {company['iconiq_similar_to']}"
                                    ).classes("text-xs text-gray-500")

                            if company.get("iconiq_similarity_score"):
                                ui.badge(
                                    f"{company['iconiq_similarity_score']:.0%} match"
                                ).classes("bg-purple-200 text-purple-700")

        # Report selection handler
        def on_report_select():
            if report_select.value and report_select.value in report_options:
                ui.run_async(load_report(report_options[report_select.value]))

        report_select.on("update:model-value", on_report_select)

        # Initial load
        await load_report()


async def render_top_company(rank: int, company: dict):
    """Render a top company in the report."""
    with ui.row().classes(
        "w-full items-center gap-4 p-4 border-b hover:bg-gray-50"
    ):
        # Rank
        rank_colors = {
            1: "bg-yellow-400 text-yellow-900",
            2: "bg-gray-300 text-gray-700",
            3: "bg-amber-600 text-amber-100",
        }
        rank_class = rank_colors.get(rank, "bg-gray-100 text-gray-600")
        ui.label(str(rank)).classes(
            f"w-8 h-8 rounded-full flex items-center justify-center font-bold {rank_class}"
        )

        # Company info
        with ui.column().classes("flex-grow"):
            with ui.row().classes("items-center gap-2"):
                ui.link(
                    company.get("name", "Unknown"),
                    f"/company/{company.get('id', '')}",
                ).classes("text-lg font-semibold text-blue-600 hover:underline")

                if company.get("category"):
                    ui.badge(company["category"]).classes("bg-gray-100")

            if company.get("llm_summary"):
                ui.label(company["llm_summary"][:150] + "...").classes(
                    "text-sm text-gray-500 mt-1"
                )

        # Metrics
        with ui.row().classes("items-center gap-4"):
            if company.get("arr_estimate"):
                with ui.column().classes("text-center"):
                    ui.label("ARR").classes("text-xs text-gray-400")
                    ui.label(f"${company['arr_estimate']}M").classes(
                        "font-bold text-green-600"
                    )

            if company.get("final_weight") or company.get("weight"):
                with ui.column().classes("text-center"):
                    ui.label("Score").classes("text-xs text-gray-400")
                    weight = company.get("final_weight") or company.get("weight", 0)
                    ui.label(f"{weight:.1f}").classes("font-bold text-blue-600")


async def generate_new_report():
    """Generate a new weekly report."""
    from db import (
        get_top_companies,
        get_funding_mentions,
        insert_weekly_report,
    )
    from llm.analyzer import generate_weekly_summary

    ui.notify("Generating new report...", type="info")

    try:
        # Get data for the report
        today = datetime.utcnow().date()
        week_start = today - timedelta(days=7)

        # Get top companies
        top_companies_raw = await get_top_companies(limit=10)
        top_companies = []
        for item in top_companies_raw:
            company = item.get("companies", {})
            company["final_weight"] = item.get("final_weight", 0)
            top_companies.append(company)

        # Get rising stars (sort by trend multiplier)
        rising_stars_raw = await get_top_companies(limit=20)
        rising_stars = sorted(
            [
                {
                    **item.get("companies", {}),
                    "trend_multiplier": item.get("trend_multiplier", 1.0),
                }
                for item in rising_stars_raw
            ],
            key=lambda x: x.get("trend_multiplier", 1.0),
            reverse=True,
        )[:5]

        # Get funding mentions
        funding_mentions = await get_funding_mentions(days=7)

        # Get ICONIQ matches (from top companies with high similarity)
        iconiq_matches = [
            c for c in top_companies if c.get("iconiq_similarity_score", 0) > 0.7
        ]

        # Generate summary using LLM
        executive_summary = await generate_weekly_summary(
            top_companies,
            rising_stars,
            funding_mentions,
            iconiq_matches,
        )

        # Create report
        report_data = {
            "week_start": week_start.isoformat(),
            "week_end": today.isoformat(),
            "top_companies": top_companies,
            "rising_stars": rising_stars,
            "iconiq_matches": iconiq_matches,
            "report_json": {
                "executive_summary": executive_summary,
                "funding_mentions_count": len(funding_mentions),
            },
        }

        await insert_weekly_report(report_data)

        ui.notify("Report generated successfully!", type="positive")
        ui.navigate.reload()

    except Exception as e:
        ui.notify(f"Error generating report: {str(e)}", type="negative")
