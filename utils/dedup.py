"""Deduplication utilities for company records."""

import re
from typing import Optional

from fuzzywuzzy import fuzz


def normalize_company_name(name: str) -> str:
    """Normalize company name for comparison."""
    if not name:
        return ""

    # Convert to lowercase
    name = name.lower()

    # Remove common suffixes
    suffixes = [
        r"\s*(inc\.?|incorporated)",
        r"\s*(llc|l\.l\.c\.)",
        r"\s*(ltd\.?|limited)",
        r"\s*(corp\.?|corporation)",
        r"\s*(co\.?|company)",
        r"\s*(technologies|technology|tech)",
        r"\s*(labs?|laboratories)",
        r"\s*(software|solutions|systems)",
        r"\s*(group|holdings|enterprises)",
        r"\s*(international|global)",
        r"\s*,?\s*(the)",
    ]

    for suffix in suffixes:
        name = re.sub(suffix, "", name, flags=re.IGNORECASE)

    # Remove special characters and extra spaces
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", "", name)

    return name.strip()


def fuzzy_match_companies(
    name1: str, name2: str, threshold: float = 0.85
) -> tuple[bool, float]:
    """Check if two company names match using fuzzy matching."""
    # Normalize both names
    norm1 = normalize_company_name(name1)
    norm2 = normalize_company_name(name2)

    # Exact match after normalization
    if norm1 == norm2:
        return True, 1.0

    # Calculate various fuzzy ratios
    ratio = fuzz.ratio(norm1, norm2) / 100
    partial_ratio = fuzz.partial_ratio(norm1, norm2) / 100
    token_sort = fuzz.token_sort_ratio(name1.lower(), name2.lower()) / 100
    token_set = fuzz.token_set_ratio(name1.lower(), name2.lower()) / 100

    # Use the best score
    best_score = max(ratio, partial_ratio, token_sort, token_set)

    return best_score >= threshold, best_score


async def find_duplicates(
    company_name: str,
    embedding: Optional[list[float]] = None,
    name_threshold: float = 0.85,
    semantic_threshold: float = 0.85,
) -> list[dict]:
    """Find potential duplicate companies."""
    from db import find_duplicate_companies as db_find_duplicates

    # Use database function for efficient search
    duplicates = await db_find_duplicates(
        company_name, embedding, max(name_threshold, semantic_threshold)
    )

    # Re-check with fuzzy matching for name-based matches
    results = []
    for dup in duplicates:
        if dup["similarity_type"] == "name":
            is_match, score = fuzzy_match_companies(
                company_name, dup["name"], name_threshold
            )
            if is_match:
                dup["similarity_score"] = score
                results.append(dup)
        else:
            # Semantic match - keep as-is
            results.append(dup)

    return results


def merge_company_records(primary: dict, secondary: dict) -> dict:
    """Merge two company records, preferring primary's non-null values."""
    merged = primary.copy()

    # Fields to potentially merge from secondary
    mergeable_fields = [
        "description",
        "website_url",
        "logo_url",
        "founded_year",
        "funding_stage",
        "arr_estimate",
        "arr_source",
        "employee_count",
        "employee_growth_6m",
        "headquarters",
        "category",
        "subcategory",
        "total_raised",
        "last_funding_date",
        "last_funding_amount",
        "last_funding_round",
    ]

    for field in mergeable_fields:
        if not merged.get(field) and secondary.get(field):
            merged[field] = secondary[field]

    # Merge array fields
    array_fields = ["c_suite", "customers", "investors", "competitors", "tech_stack"]

    for field in array_fields:
        primary_list = merged.get(field, []) or []
        secondary_list = secondary.get(field, []) or []

        if isinstance(primary_list, list) and isinstance(secondary_list, list):
            # Dedupe by converting to set of tuples (for dicts) or strings
            combined = []
            seen = set()

            for item in primary_list + secondary_list:
                if isinstance(item, dict):
                    key = tuple(sorted(item.items()))
                else:
                    key = str(item)

                if key not in seen:
                    seen.add(key)
                    combined.append(item)

            merged[field] = combined

    return merged


async def deduplicate_company(
    company_data: dict,
    auto_merge: bool = False,
) -> tuple[dict, Optional[str]]:
    """
    Check for duplicates and optionally merge.

    Returns:
        (company_data, existing_id) - if duplicate found and merged
        (company_data, None) - if no duplicate found
    """
    from db import get_company, upsert_company
    from llm.embeddings import embedding_service

    name = company_data.get("name", "")
    if not name:
        return company_data, None

    # Generate embedding for semantic dedup
    text = embedding_service.create_company_text(company_data)
    embedding = embedding_service.embed(text)

    # Find duplicates
    duplicates = await find_duplicates(name, embedding)

    if not duplicates:
        return company_data, None

    # Get the best match
    best_match = max(duplicates, key=lambda x: x["similarity_score"])

    if auto_merge:
        # Fetch full existing record
        existing = await get_company(best_match["id"])
        if existing:
            # Merge records
            merged = merge_company_records(existing, company_data)
            # Update in database
            await upsert_company(merged)
            return merged, best_match["id"]

    return company_data, best_match["id"]


async def batch_deduplicate(
    company_ids: list[str],
    similarity_threshold: float = 0.85,
) -> list[dict]:
    """
    Find all duplicate clusters among a set of companies.

    Returns list of clusters, where each cluster contains similar companies.
    """
    from db import get_company
    from llm.embeddings import embedding_service

    # Fetch all companies
    companies = []
    for cid in company_ids:
        company = await get_company(cid)
        if company:
            companies.append(company)

    # Generate embeddings for those without
    for company in companies:
        if not company.get("embedding"):
            text = embedding_service.create_company_text(company)
            company["embedding"] = embedding_service.embed(text)

    # Find clusters using union-find
    parent = {c["id"]: c["id"] for c in companies}

    def find(x):
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    def union(x, y):
        px, py = find(x), find(y)
        if px != py:
            parent[px] = py

    # Compare all pairs
    for i, c1 in enumerate(companies):
        for c2 in companies[i + 1 :]:
            # Name-based match
            is_match, _ = fuzzy_match_companies(
                c1["name"], c2["name"], similarity_threshold
            )

            if is_match:
                union(c1["id"], c2["id"])
                continue

            # Embedding-based match
            if c1.get("embedding") and c2.get("embedding"):
                similarity = embedding_service.cosine_similarity(
                    c1["embedding"], c2["embedding"]
                )
                if similarity >= similarity_threshold:
                    union(c1["id"], c2["id"])

    # Group into clusters
    clusters = {}
    for company in companies:
        root = find(company["id"])
        if root not in clusters:
            clusters[root] = []
        clusters[root].append(company)

    # Only return clusters with more than one company
    return [cluster for cluster in clusters.values() if len(cluster) > 1]
