"""Supabase database client with all feature integrations."""

from datetime import datetime, date
from typing import Optional
import json

from supabase import create_client, Client
from config import get_settings

settings = get_settings()

# Global client instance
_client: Optional[Client] = None


async def init_db() -> Client:
    """Initialize the Supabase client."""
    global _client
    if _client is None:
        _client = create_client(settings.supabase_url, settings.supabase_key)
    return _client


def get_client() -> Client:
    """Get the Supabase client instance."""
    global _client
    if _client is None:
        _client = create_client(settings.supabase_url, settings.supabase_key)
    return _client


# ===========================================
# COMPANY OPERATIONS
# ===========================================


async def get_company(company_id: str) -> Optional[dict]:
    """Get a company by ID."""
    client = get_client()
    result = client.table("companies").select("*").eq("id", company_id).single().execute()
    return result.data


async def get_company_by_name(name: str) -> Optional[dict]:
    """Get a company by normalized name."""
    client = get_client()
    normalized = name.lower().replace(" ", "")
    result = (
        client.table("companies")
        .select("*")
        .eq("normalized_name", normalized)
        .single()
        .execute()
    )
    return result.data


async def get_company_with_history(company_id: str) -> dict:
    """Get company with scores and mentions."""
    client = get_client()

    # Get company
    company = (
        client.table("companies").select("*").eq("id", company_id).single().execute()
    )

    # Get recent scores
    scores = (
        client.table("company_scores")
        .select("*")
        .eq("company_id", company_id)
        .order("score_date", desc=True)
        .limit(30)
        .execute()
    )

    # Get recent mentions
    mentions = (
        client.table("mentions")
        .select("*")
        .eq("company_id", company_id)
        .order("published_at", desc=True)
        .limit(20)
        .execute()
    )

    return {
        "company": company.data,
        "scores": scores.data,
        "mentions": mentions.data,
    }


async def get_top_companies(
    limit: int = 50,
    category: Optional[str] = None,
    stage: Optional[str] = None,
    min_weight: float = 0,
) -> list[dict]:
    """Get top companies by weight."""
    client = get_client()

    # Get latest scores with company data
    query = (
        client.table("company_scores")
        .select(
            """
            *,
            companies!inner(
                id, name, category, subcategory, funding_stage,
                arr_estimate, employee_count, headquarters,
                llm_summary, website_url, logo_url,
                iconiq_similar_to, iconiq_similarity_score
            )
        """
        )
        .gte("final_weight", min_weight)
        .order("final_weight", desc=True)
        .limit(limit)
    )

    if category:
        query = query.eq("companies.category", category)
    if stage:
        query = query.eq("companies.funding_stage", stage)

    result = query.execute()
    return result.data


async def upsert_company(company_data: dict) -> dict:
    """Insert or update a company."""
    client = get_client()

    # Normalize name for dedup
    if "name" in company_data and "normalized_name" not in company_data:
        company_data["normalized_name"] = company_data["name"].lower().replace(" ", "")

    result = (
        client.table("companies")
        .upsert(company_data, on_conflict="normalized_name")
        .execute()
    )
    return result.data[0] if result.data else None


async def update_company_llm_analysis(company_id: str, analysis: dict) -> dict:
    """Update company with LLM analysis results."""
    client = get_client()
    result = (
        client.table("companies").update(analysis).eq("id", company_id).execute()
    )
    return result.data[0] if result.data else None


async def update_company_embedding(company_id: str, embedding: list[float]) -> dict:
    """Update company embedding vector."""
    client = get_client()
    result = (
        client.table("companies")
        .update({"embedding": embedding})
        .eq("id", company_id)
        .execute()
    )
    return result.data[0] if result.data else None


# ===========================================
# SCORE OPERATIONS
# ===========================================


async def insert_company_score(score_data: dict) -> dict:
    """Insert a new company score."""
    client = get_client()
    result = client.table("company_scores").insert(score_data).execute()
    return result.data[0] if result.data else None


async def update_company_scores_llm(company_id: str, llm_scores: dict) -> dict:
    """Update today's score with LLM scores."""
    client = get_client()
    today = date.today().isoformat()

    # Upsert score for today
    score_data = {
        "company_id": company_id,
        "score_date": today,
        **llm_scores,
    }

    result = (
        client.table("company_scores")
        .upsert(score_data, on_conflict="company_id,score_date")
        .execute()
    )
    return result.data[0] if result.data else None


async def get_company_score_history(
    company_id: str, days: int = 30
) -> list[dict]:
    """Get score history for a company."""
    client = get_client()
    result = (
        client.table("company_scores")
        .select("*")
        .eq("company_id", company_id)
        .order("score_date", desc=True)
        .limit(days)
        .execute()
    )
    return result.data


# ===========================================
# MENTION OPERATIONS
# ===========================================


async def insert_mention(mention_data: dict) -> dict:
    """Insert a new mention."""
    client = get_client()
    result = client.table("mentions").insert(mention_data).execute()
    return result.data[0] if result.data else None


async def get_recent_mentions_for_company(
    company_id: str, limit: int = 20
) -> list[dict]:
    """Get recent mentions for a company."""
    client = get_client()
    result = (
        client.table("mentions")
        .select("*")
        .eq("company_id", company_id)
        .order("published_at", desc=True)
        .limit(limit)
        .execute()
    )
    return result.data


async def check_mention_exists(url: str) -> bool:
    """Check if a mention URL already exists."""
    client = get_client()
    result = client.table("mentions").select("id").eq("url", url).execute()
    return len(result.data) > 0


async def get_funding_mentions(days: int = 7) -> list[dict]:
    """Get recent funding mentions."""
    client = get_client()
    result = (
        client.table("mentions")
        .select("*, companies(name, category)")
        .eq("mention_type", "funding")
        .order("published_at", desc=True)
        .limit(50)
        .execute()
    )
    return result.data


# ===========================================
# RAW SCRAPE OPERATIONS
# ===========================================


async def insert_raw_scrape(scrape_data: dict) -> dict:
    """Insert raw scrape data."""
    client = get_client()
    result = client.table("raw_scrapes").insert(scrape_data).execute()
    return result.data[0] if result.data else None


async def get_pending_scrapes(limit: int = 100) -> list[dict]:
    """Get pending raw scrapes for processing."""
    client = get_client()
    result = (
        client.table("raw_scrapes")
        .select("*")
        .eq("processing_status", "pending")
        .order("created_at", desc=False)
        .limit(limit)
        .execute()
    )
    return result.data


async def update_scrape_status(
    scrape_id: str, status: str, error: Optional[str] = None
) -> dict:
    """Update raw scrape processing status."""
    client = get_client()
    update_data = {"processing_status": status}
    if error:
        update_data["error_message"] = error

    result = (
        client.table("raw_scrapes").update(update_data).eq("id", scrape_id).execute()
    )
    return result.data[0] if result.data else None


# ===========================================
# SCRAPE LOG OPERATIONS
# ===========================================


async def log_scrape(log_data: dict) -> dict:
    """Log a scraper run."""
    client = get_client()
    result = client.table("scrape_logs").insert(log_data).execute()
    return result.data[0] if result.data else None


async def get_scrape_logs(source: Optional[str] = None, limit: int = 20) -> list[dict]:
    """Get recent scrape logs."""
    client = get_client()
    query = (
        client.table("scrape_logs")
        .select("*")
        .order("started_at", desc=True)
        .limit(limit)
    )

    if source:
        query = query.eq("source", source)

    result = query.execute()
    return result.data


# ===========================================
# ICONIQ PORTFOLIO OPERATIONS
# ===========================================


async def get_iconiq_portfolio() -> list[dict]:
    """Get all ICONIQ portfolio companies."""
    client = get_client()
    result = client.table("iconiq_portfolio").select("*").execute()
    return result.data


async def upsert_iconiq_company(company_data: dict) -> dict:
    """Insert or update an ICONIQ portfolio company."""
    client = get_client()

    if "name" in company_data and "normalized_name" not in company_data:
        company_data["normalized_name"] = company_data["name"].lower().replace(" ", "")

    result = (
        client.table("iconiq_portfolio")
        .upsert(company_data, on_conflict="name")
        .execute()
    )
    return result.data[0] if result.data else None


# ===========================================
# SEARCH OPERATIONS
# ===========================================


async def full_text_search(query: str, limit: int = 20) -> list[dict]:
    """Perform full-text search on companies."""
    client = get_client()
    result = (
        client.table("companies")
        .select("*")
        .text_search("search_vector", query)
        .eq("is_active", True)
        .limit(limit)
        .execute()
    )
    return result.data


async def hybrid_search(
    query: str,
    query_embedding: list[float],
    limit: int = 20,
    text_weight: float = 0.5,
    semantic_weight: float = 0.5,
) -> list[dict]:
    """Perform hybrid text + semantic search using RPC."""
    client = get_client()
    result = client.rpc(
        "hybrid_search",
        {
            "search_query": query,
            "query_embedding": query_embedding,
            "match_count": limit,
            "text_weight": text_weight,
            "semantic_weight": semantic_weight,
        },
    ).execute()
    return result.data


async def find_similar_companies(
    embedding: list[float], limit: int = 10, min_similarity: float = 0.5
) -> list[dict]:
    """Find similar companies using vector similarity."""
    client = get_client()
    result = client.rpc(
        "find_similar_companies",
        {
            "query_embedding": embedding,
            "match_count": limit,
            "min_similarity": min_similarity,
        },
    ).execute()
    return result.data


async def find_similar_companies_by_id(
    company_id: str, limit: int = 10
) -> list[dict]:
    """Find companies similar to a given company."""
    client = get_client()

    # Get company embedding
    company = await get_company(company_id)
    if not company or not company.get("embedding"):
        return []

    return await find_similar_companies(company["embedding"], limit)


async def find_iconiq_similar(company_name: str, limit: int = 10) -> list[dict]:
    """Find companies similar to an ICONIQ portfolio company."""
    client = get_client()
    result = client.rpc(
        "find_iconiq_similar",
        {"iconiq_company_name": company_name, "match_count": limit},
    ).execute()
    return result.data


# ===========================================
# WEEKLY REPORT OPERATIONS
# ===========================================


async def get_latest_weekly_report() -> Optional[dict]:
    """Get the most recent weekly report."""
    client = get_client()
    result = (
        client.table("weekly_reports")
        .select("*")
        .order("week_start", desc=True)
        .limit(1)
        .single()
        .execute()
    )
    return result.data


async def insert_weekly_report(report_data: dict) -> dict:
    """Insert a new weekly report."""
    client = get_client()
    result = client.table("weekly_reports").insert(report_data).execute()
    return result.data[0] if result.data else None


async def get_weekly_reports(limit: int = 10) -> list[dict]:
    """Get recent weekly reports."""
    client = get_client()
    result = (
        client.table("weekly_reports")
        .select("*")
        .order("week_start", desc=True)
        .limit(limit)
        .execute()
    )
    return result.data


# ===========================================
# USER ALERT OPERATIONS
# ===========================================


async def get_user_alerts(user_id: Optional[str] = None) -> list[dict]:
    """Get user alerts."""
    client = get_client()
    query = client.table("user_alerts").select("*").eq("is_active", True)

    if user_id:
        query = query.eq("user_id", user_id)

    result = query.execute()
    return result.data


async def upsert_user_alert(alert_data: dict) -> dict:
    """Insert or update a user alert."""
    client = get_client()
    result = client.table("user_alerts").upsert(alert_data).execute()
    return result.data[0] if result.data else None


# ===========================================
# DUPLICATE DETECTION
# ===========================================


async def find_duplicate_companies(
    name: str,
    embedding: Optional[list[float]] = None,
    threshold: float = 0.85,
) -> list[dict]:
    """Find potential duplicate companies."""
    client = get_client()
    params = {"p_name": name, "p_threshold": threshold}
    if embedding:
        params["p_embedding"] = embedding

    result = client.rpc("find_duplicate_companies", params).execute()
    return result.data


# ===========================================
# STATISTICS
# ===========================================


async def get_dashboard_stats() -> dict:
    """Get dashboard statistics."""
    client = get_client()

    # Total companies
    companies = (
        client.table("companies")
        .select("id", count="exact")
        .eq("is_active", True)
        .execute()
    )

    # Companies with ARR >= 10M
    target_companies = (
        client.table("companies")
        .select("id", count="exact")
        .eq("is_active", True)
        .gte("arr_estimate", 10)
        .execute()
    )

    # Recent mentions (7 days)
    mentions = (
        client.table("mentions")
        .select("id", count="exact")
        .gte("published_at", (datetime.utcnow().date()).isoformat())
        .execute()
    )

    # Average weight
    scores = (
        client.table("company_scores")
        .select("final_weight")
        .eq("score_date", date.today().isoformat())
        .execute()
    )

    avg_weight = 0
    if scores.data:
        weights = [s["final_weight"] for s in scores.data if s.get("final_weight")]
        avg_weight = sum(weights) / len(weights) if weights else 0

    return {
        "total_companies": companies.count,
        "target_companies": target_companies.count,
        "recent_mentions": mentions.count,
        "average_weight": round(avg_weight, 1),
    }


async def get_category_breakdown() -> list[dict]:
    """Get company count by category."""
    client = get_client()
    result = (
        client.table("companies")
        .select("category")
        .eq("is_active", True)
        .execute()
    )

    # Count by category
    counts = {}
    for row in result.data:
        cat = row.get("category") or "Unknown"
        counts[cat] = counts.get(cat, 0) + 1

    return [{"category": k, "count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]
