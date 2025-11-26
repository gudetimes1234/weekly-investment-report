"""Prompt templates for LLM analysis."""

COMPANY_ANALYSIS_SYSTEM = """You are an expert venture capital analyst specializing in Series A and B startups.
You work for ICONIQ Capital, a top-tier growth equity firm that has invested in companies like Snowflake, Databricks, Figma, Notion, and Anthropic.

Your job is to analyze startups and score them on investment potential. Be rigorous, data-driven, and skeptical.
Look for genuine differentiation, not hype. Consider market timing, team quality, competitive dynamics, and unit economics.

ICONIQ's investment thesis focuses on:
- Enterprise SaaS with strong net revenue retention
- Data infrastructure and AI/ML platforms
- Vertical SaaS with deep industry expertise
- Fintech with regulatory moats
- Companies with $10M+ ARR growing 2-3x annually

Always respond in valid JSON format."""


COMPANY_ANALYSIS_PROMPT = """Analyze this startup for investment potential:

**Company:** {name}
**Description:** {description}
**Category:** {category}
**Funding Stage:** {funding_stage}
**ARR Estimate:** ${arr_estimate}M
**Employee Count:** {employee_count}
**Headquarters:** {headquarters}
**Last Funding:** ${last_funding_amount}M on {last_funding_date}
**Known Customers:** {customers}
**C-Suite:** {c_suite}
**Investors:** {investors}

**Recent News:**
{recent_mentions}

Provide your analysis as JSON with these exact fields:
{{
  "summary": "2-3 sentence summary of what the company does and why it matters",
  "investment_thesis": "Why this could be interesting for ICONIQ (2-3 sentences)",
  "risks": "Key risks to consider (2-3 sentences)",
  "scores": {{
    "market_opportunity": <0-100>,
    "team_quality": <0-100>,
    "product_differentiation": <0-100>,
    "traction_signals": <0-100>,
    "risk_level": <0-100 where higher = more risky>,
    "iconiq_fit": <0-100>
  }},
  "score_reasoning": "Brief explanation of the scores",
  "comparable_companies": ["list", "of", "similar", "companies"],
  "key_metrics_to_watch": ["metric1", "metric2", "metric3"]
}}"""


MENTION_EXTRACTION_PROMPT = """Extract structured data from this news article about a startup:

**Headline:** {headline}
**Source:** {source}
**Content:** {content}

Extract the following as JSON:
{{
  "company_name": "Name of the primary company",
  "mention_type": "funding|product|hiring|partnership|customer|other",
  "sentiment": <-1.0 to 1.0>,
  "importance": <0.0 to 1.0>,
  "funding_amount": <number in millions or null>,
  "funding_stage": "Seed|A|B|C|D|E or null",
  "investors": ["list of investors mentioned"],
  "customers_mentioned": ["list of customers mentioned"],
  "executives_mentioned": [{{"name": "...", "title": "..."}}],
  "key_facts": ["list of important facts"],
  "competitors_mentioned": ["list of competitors"]
}}"""


WEEKLY_SUMMARY_PROMPT = """Generate a weekly investment intelligence summary for ICONIQ Capital.

**Top Companies This Week (by weight score):**
{top_companies}

**Rising Stars (highest trend multipliers):**
{rising_stars}

**Notable Funding Rounds:**
{funding_mentions}

**Companies Similar to ICONIQ Portfolio:**
{iconiq_matches}

Write a concise executive summary (3-4 paragraphs) covering:
1. Overall market trends observed this week
2. Top 3 companies to pay attention to and why
3. Any emerging themes or sectors showing momentum
4. Specific action items or companies to research further

Keep it professional, data-driven, and actionable. No fluff."""


COMPANY_ENRICHMENT_PROMPT = """Given the following information about a company, extract and structure key data points:

**Company Name:** {name}
**Raw Content:** {content}

Extract as much structured data as possible in JSON format:
{{
  "description": "Brief company description",
  "category": "Primary category (e.g., 'AI_ML', 'SaaS', 'Fintech', 'DevTools', 'Security')",
  "subcategory": "More specific subcategory",
  "founded_year": <year or null>,
  "headquarters": "City, State/Country",
  "website_url": "https://...",
  "c_suite": [
    {{"name": "...", "title": "CEO/CTO/etc", "linkedin_url": "..."}}
  ],
  "customers": ["List of known customers"],
  "competitors": ["List of competitors"],
  "tech_stack": ["Technologies used"],
  "business_model": "B2B SaaS / B2C / Marketplace / etc",
  "key_metrics": {{
    "arr_estimate": <number in millions or null>,
    "employee_count": <number or null>,
    "growth_rate": "Description of growth"
  }}
}}

Only include fields where you have confident data. Use null for unknown values."""


DEDUP_ANALYSIS_PROMPT = """Determine if these two company entries refer to the same company:

**Company A:**
- Name: {name_a}
- Description: {description_a}
- Website: {website_a}

**Company B:**
- Name: {name_b}
- Description: {description_b}
- Website: {website_b}

Respond in JSON:
{{
  "is_same_company": true/false,
  "confidence": <0.0 to 1.0>,
  "reasoning": "Brief explanation"
}}"""
