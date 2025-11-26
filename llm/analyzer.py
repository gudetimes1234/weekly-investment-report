"""Company analysis orchestration using LLM."""

import asyncio
from datetime import datetime
from typing import Optional

from .client import llm_client
from .prompts import (
    COMPANY_ANALYSIS_SYSTEM,
    COMPANY_ANALYSIS_PROMPT,
    MENTION_EXTRACTION_PROMPT,
    WEEKLY_SUMMARY_PROMPT,
)
from .embeddings import embedding_service


async def analyze_company(company_id: str) -> Optional[dict]:
    """Run full LLM analysis on a company."""
    # Import here to avoid circular imports
    from db import (
        get_company_with_history,
        update_company_llm_analysis,
        update_company_scores_llm,
    )

    # Fetch company data
    data = await get_company_with_history(company_id)
    company = data["company"]
    mentions = data["mentions"]

    if not company:
        return None

    # Format recent mentions for prompt
    mentions_text = (
        "\n".join(
            [
                f"- [{m.get('source', 'Unknown')}] {m.get('headline', 'No headline')} ({m.get('published_at', 'Unknown date')[:10] if m.get('published_at') else 'Unknown date'})"
                for m in mentions[:10]
            ]
        )
        or "No recent news mentions"
    )

    # Format customers
    customers = company.get("customers", [])
    if isinstance(customers, list):
        customers_str = ", ".join(customers[:10]) or "Unknown"
    else:
        customers_str = "Unknown"

    # Format c_suite
    c_suite = company.get("c_suite", [])
    if isinstance(c_suite, list):
        c_suite_str = (
            ", ".join(
                [
                    f"{e.get('name', 'Unknown')} ({e.get('title', 'Unknown')})"
                    for e in c_suite[:5]
                    if isinstance(e, dict)
                ]
            )
            or "Unknown"
        )
    else:
        c_suite_str = "Unknown"

    # Format investors
    investors = company.get("investors", [])
    if isinstance(investors, list):
        investors_str = ", ".join(investors[:10]) or "Unknown"
    else:
        investors_str = "Unknown"

    # Build prompt
    prompt = COMPANY_ANALYSIS_PROMPT.format(
        name=company.get("name", "Unknown"),
        description=company.get("description", "No description available"),
        category=company.get("category", "Unknown"),
        funding_stage=company.get("funding_stage", "Unknown"),
        arr_estimate=company.get("arr_estimate", "Unknown"),
        employee_count=company.get("employee_count", "Unknown"),
        headquarters=company.get("headquarters", "Unknown"),
        last_funding_amount=company.get("last_funding_amount", "Unknown"),
        last_funding_date=company.get("last_funding_date", "Unknown"),
        customers=customers_str,
        c_suite=c_suite_str,
        investors=investors_str,
        recent_mentions=mentions_text,
    )

    # Generate analysis
    try:
        analysis = await llm_client.generate_json(prompt, COMPANY_ANALYSIS_SYSTEM)
    except Exception as e:
        print(f"LLM analysis failed for {company.get('name', 'Unknown')}: {e}")
        return None

    # Update company with LLM analysis
    await update_company_llm_analysis(
        company_id,
        {
            "llm_summary": analysis.get("summary"),
            "llm_investment_thesis": analysis.get("investment_thesis"),
            "llm_risks": analysis.get("risks"),
            "llm_score_reasoning": analysis.get("score_reasoning"),
            "llm_analyzed_at": datetime.utcnow().isoformat(),
        },
    )

    # Update scores with LLM scores
    scores = analysis.get("scores", {})
    await update_company_scores_llm(
        company_id,
        {
            "llm_market_score": scores.get("market_opportunity", 50),
            "llm_team_score": scores.get("team_quality", 50),
            "llm_product_score": scores.get("product_differentiation", 50),
            "llm_traction_score": scores.get("traction_signals", 50),
            "llm_risk_score": scores.get("risk_level", 50),
            "llm_iconiq_fit_score": scores.get("iconiq_fit", 50),
            "llm_raw_response": analysis,
        },
    )

    return analysis


async def extract_mention_data(mention: dict) -> dict:
    """Extract structured data from a news mention using LLM."""
    content = mention.get("full_text", mention.get("snippet", ""))

    prompt = MENTION_EXTRACTION_PROMPT.format(
        headline=mention.get("headline", ""),
        source=mention.get("source", ""),
        content=content[:2000] if content else "",
    )

    try:
        extracted = await llm_client.generate_json(prompt)
        return extracted
    except Exception as e:
        print(f"Mention extraction failed: {e}")
        return {}


async def generate_company_embedding(company: dict) -> list:
    """Generate embedding for a company."""
    text = embedding_service.create_company_text(company)
    return await embedding_service.embed_async(text)


async def generate_mention_embedding(mention: dict) -> list:
    """Generate embedding for a mention."""
    text = embedding_service.create_mention_text(mention)
    return await embedding_service.embed_async(text)


async def batch_analyze_companies(
    company_ids: list, max_concurrent: int = 3
) -> list:
    """Analyze multiple companies with rate limiting."""
    from config import get_settings

    settings = get_settings()
    semaphore = asyncio.Semaphore(max_concurrent)

    async def analyze_with_semaphore(company_id):
        async with semaphore:
            result = await analyze_company(company_id)
            await asyncio.sleep(settings.llm_rate_limit_delay)
            return result

    tasks = [analyze_with_semaphore(cid) for cid in company_ids]
    return await asyncio.gather(*tasks, return_exceptions=True)


async def generate_weekly_summary(
    top_companies: list,
    rising_stars: list,
    funding_mentions: list,
    iconiq_matches: list,
) -> str:
    """Generate weekly summary using LLM."""

    def format_company_list(companies: list) -> str:
        """Format a list of companies for the prompt."""
        lines = []
        for c in companies[:10]:
            name = c.get("name", "Unknown")
            category = c.get("category", "Unknown")
            weight = c.get("final_weight", c.get("weight", 0))
            summary = c.get("llm_summary", "No summary")
            lines.append(f"- {name} ({category}): Weight {weight:.1f} - {summary}")
        return "\n".join(lines) or "None"

    def format_funding_list(mentions: list) -> str:
        """Format funding mentions for the prompt."""
        lines = []
        for m in mentions[:10]:
            headline = m.get("headline", "Unknown")
            source = m.get("source", "Unknown")
            lines.append(f"- {headline} ({source})")
        return "\n".join(lines) or "None"

    prompt = WEEKLY_SUMMARY_PROMPT.format(
        top_companies=format_company_list(top_companies),
        rising_stars=format_company_list(rising_stars),
        funding_mentions=format_funding_list(funding_mentions),
        iconiq_matches=format_company_list(iconiq_matches),
    )

    try:
        summary = await llm_client.generate(prompt)
        return summary
    except Exception as e:
        print(f"Weekly summary generation failed: {e}")
        return "Weekly summary generation failed. Please check the logs."
