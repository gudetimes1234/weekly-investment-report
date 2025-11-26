"""Main application entry point for the ICONIQ Startup Intelligence Platform."""

from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from nicegui import app, ui

from db import init_db
from ui.dashboard import create_dashboard
from ui.company_detail import create_company_detail
from ui.weekly_report import create_weekly_report
from ui.admin import create_admin
from ui.search import create_search_page


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Initialize database connection
    await init_db()
    yield


# Create FastAPI app
init_app = FastAPI(
    title="ICONIQ Startup Intelligence",
    description="Startup tracking and analysis platform for ICONIQ Capital",
    version="1.0.0",
    lifespan=lifespan,
)

# Add CORS middleware
init_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===========================================
# NiceGUI Pages
# ===========================================


@ui.page("/")
async def dashboard_page():
    """Main dashboard page."""
    await create_dashboard()


@ui.page("/search")
async def search_page():
    """Search page."""
    await create_search_page()


@ui.page("/company/{company_id}")
async def company_page(company_id: str):
    """Company detail page."""
    await create_company_detail(company_id)


@ui.page("/weekly-report")
async def report_page():
    """Weekly report page."""
    await create_weekly_report()


@ui.page("/admin")
async def admin_page():
    """Admin panel page."""
    await create_admin()


# ===========================================
# REST API Endpoints
# ===========================================


@init_app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "version": "1.0.0"}


@init_app.get("/api/companies")
async def get_companies(
    category: str = None,
    stage: str = None,
    min_weight: float = 0,
    limit: int = 50,
):
    """Get top companies by weight."""
    from db import get_top_companies

    try:
        companies = await get_top_companies(limit, category, stage, min_weight)
        return {"companies": companies, "count": len(companies)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/companies/{company_id}")
async def get_company(company_id: str):
    """Get a specific company."""
    from db import get_company_with_history

    try:
        data = await get_company_with_history(company_id)
        if not data.get("company"):
            raise HTTPException(status_code=404, detail="Company not found")
        return data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/search")
async def search_companies(q: str, limit: int = 20):
    """Search companies using hybrid search."""
    from db import hybrid_search
    from llm.embeddings import embedding_service

    if not q or len(q) < 2:
        raise HTTPException(status_code=400, detail="Query must be at least 2 characters")

    try:
        embedding = embedding_service.embed(q)
        results = await hybrid_search(q, embedding, limit)
        return {"results": results, "query": q, "count": len(results)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/similar/{company_id}")
async def get_similar_companies(company_id: str, limit: int = 10):
    """Get companies similar to a given company."""
    from db import find_similar_companies_by_id

    try:
        similar = await find_similar_companies_by_id(company_id, limit)
        return {"similar": similar, "count": len(similar)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.post("/api/scrape/{source}")
async def trigger_scrape(source: str):
    """Trigger a scraper run."""
    from scrapers import get_scraper

    scraper = get_scraper(source)
    if not scraper:
        raise HTTPException(status_code=404, detail=f"Unknown source: {source}")

    try:
        result = await scraper.run()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.post("/api/scrape")
async def trigger_all_scrapers():
    """Trigger all scrapers."""
    from scrapers import get_all_scrapers

    results = []
    for scraper in get_all_scrapers():
        try:
            result = await scraper.run()
            results.append({"source": scraper.name, "result": result})
        except Exception as e:
            results.append({"source": scraper.name, "error": str(e)})

    return {"results": results}


@init_app.post("/api/analyze/{company_id}")
async def trigger_analysis(company_id: str):
    """Trigger AI analysis for a company."""
    from llm.analyzer import analyze_company

    try:
        result = await analyze_company(company_id)
        if result:
            return {"status": "success", "analysis": result}
        else:
            raise HTTPException(status_code=500, detail="Analysis failed")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.post("/api/analyze/batch")
async def trigger_batch_analysis(company_ids: list[str], max_concurrent: int = 3):
    """Trigger batch AI analysis."""
    from llm.analyzer import batch_analyze_companies

    if not company_ids:
        raise HTTPException(status_code=400, detail="No company IDs provided")

    try:
        results = await batch_analyze_companies(company_ids, max_concurrent)
        success_count = sum(1 for r in results if r and not isinstance(r, Exception))
        return {
            "status": "completed",
            "total": len(company_ids),
            "success": success_count,
            "failed": len(company_ids) - success_count,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/reports/latest")
async def get_latest_report():
    """Get the latest weekly report."""
    from db import get_latest_weekly_report

    try:
        report = await get_latest_weekly_report()
        if not report:
            raise HTTPException(status_code=404, detail="No reports found")
        return report
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/reports")
async def get_reports(limit: int = 10):
    """Get recent weekly reports."""
    from db import get_weekly_reports

    try:
        reports = await get_weekly_reports(limit)
        return {"reports": reports, "count": len(reports)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/mentions")
async def get_mentions(days: int = 7, mention_type: str = None):
    """Get recent mentions."""
    from db import get_funding_mentions

    try:
        mentions = await get_funding_mentions(days)

        if mention_type:
            mentions = [m for m in mentions if m.get("mention_type") == mention_type]

        return {"mentions": mentions, "count": len(mentions)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/stats")
async def get_stats():
    """Get dashboard statistics."""
    from db import get_dashboard_stats, get_category_breakdown

    try:
        stats = await get_dashboard_stats()
        categories = await get_category_breakdown()
        return {"stats": stats, "categories": categories}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@init_app.get("/api/scrape-logs")
async def get_scrape_logs(source: str = None, limit: int = 20):
    """Get scraper logs."""
    from db import get_scrape_logs

    try:
        logs = await get_scrape_logs(source, limit)
        return {"logs": logs, "count": len(logs)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===========================================
# Run Application
# ===========================================


if __name__ == "__main__":
    ui.run_with(
        init_app,
        title="ICONIQ Startup Intelligence",
        favicon="📊",
        dark=False,
        reload=True,
    )
