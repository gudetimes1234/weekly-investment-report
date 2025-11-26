-- ===========================================
-- EXTENSIONS
-- ===========================================
create extension if not exists vector;
create extension if not exists pg_cron;
create extension if not exists pg_net;  -- For HTTP requests from DB

-- ===========================================
-- CORE TABLES
-- ===========================================

-- Companies being tracked
create table companies (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  normalized_name text not null unique,
  description text,
  website_url text,
  logo_url text,
  founded_year int,
  funding_stage text,  -- 'Seed', 'A', 'B', 'C', 'D', 'E', 'Public'
  arr_estimate int,    -- in millions USD
  arr_source text,     -- where we got ARR estimate
  employee_count int,
  employee_growth_6m float,  -- % growth last 6 months
  headquarters text,
  category text,
  subcategory text,

  -- Rich data (JSON)
  c_suite jsonb default '[]',
  customers jsonb default '[]',
  investors jsonb default '[]',
  competitors jsonb default '[]',
  tech_stack jsonb default '[]',

  -- Funding history
  total_raised int,  -- millions
  last_funding_date date,
  last_funding_amount int,
  last_funding_round text,

  -- ICONIQ matching
  iconiq_similar_to text,
  iconiq_similarity_score float,
  iconiq_category_match text,

  -- LLM analysis
  llm_summary text,              -- 2-3 sentence summary
  llm_investment_thesis text,    -- Why this is interesting
  llm_risks text,                -- Key risks identified
  llm_score_reasoning text,      -- Explanation of weight
  llm_analyzed_at timestamptz,

  -- Embeddings for semantic search
  embedding vector(384),         -- all-MiniLM-L6-v2 dimension
  embedding_model text default 'all-MiniLM-L6-v2',

  -- Full-text search
  search_vector tsvector generated always as (
    setweight(to_tsvector('english', coalesce(name, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(description, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(category, '')), 'C') ||
    setweight(to_tsvector('english', coalesce(llm_summary, '')), 'C')
  ) stored,

  -- Metadata
  data_quality_score float,  -- 0-1, how complete is this record
  first_seen_at timestamptz default now(),
  updated_at timestamptz default now(),
  is_active boolean default true
);

-- Time series of company scores
create table company_scores (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references companies(id) on delete cascade,
  score_date date not null,

  -- Weights
  base_weight float,
  trend_multiplier float,
  final_weight float,

  -- Factor breakdown (LLM + heuristic)
  factors jsonb,  -- {"arr": 30, "team": 20, "momentum": 15, ...}

  -- LLM-specific scores
  llm_market_score float,      -- 0-100: market opportunity
  llm_team_score float,        -- 0-100: team quality
  llm_product_score float,     -- 0-100: product differentiation
  llm_traction_score float,    -- 0-100: growth signals
  llm_risk_score float,        -- 0-100: risk level (lower = better)
  llm_iconiq_fit_score float,  -- 0-100: fit with ICONIQ thesis

  -- Raw LLM output
  llm_raw_response jsonb,

  created_at timestamptz default now(),
  unique(company_id, score_date)
);

-- News mentions from scrapers
create table mentions (
  id uuid primary key default gen_random_uuid(),
  company_id uuid references companies(id) on delete cascade,
  source text not null,
  headline text not null,
  url text not null unique,
  published_at timestamptz,

  -- Classification
  mention_type text,  -- 'funding', 'product', 'hiring', 'partnership', 'customer', 'other'
  sentiment float,    -- -1 to 1
  importance float,   -- 0 to 1

  -- Content
  snippet text,
  full_text text,

  -- LLM extraction
  llm_extracted_data jsonb,  -- {"funding_amount": 50, "stage": "B", "investors": [...]}

  -- Embedding for dedup/similarity
  embedding vector(384),

  created_at timestamptz default now()
);

-- Raw scraped data (before processing)
create table raw_scrapes (
  id uuid primary key default gen_random_uuid(),
  source text not null,
  url text not null,
  scraped_at timestamptz default now(),
  raw_html text,
  parsed_data jsonb,
  processing_status text default 'pending',  -- 'pending', 'processed', 'failed', 'skipped'
  error_message text,
  created_at timestamptz default now()
);

-- Scraper run logs
create table scrape_logs (
  id uuid primary key default gen_random_uuid(),
  source text not null,
  started_at timestamptz not null,
  finished_at timestamptz,
  status text,
  items_found int default 0,
  items_new int default 0,
  items_updated int default 0,
  errors jsonb default '[]',
  created_at timestamptz default now()
);

-- ICONIQ portfolio (reference data)
create table iconiq_portfolio (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  normalized_name text not null,
  category text,
  subcategory text,
  description text,
  website_url text,
  funding_stage text,
  investment_date date,
  is_exited boolean default false,
  embedding vector(384),
  created_at timestamptz default now()
);

-- Weekly reports archive
create table weekly_reports (
  id uuid primary key default gen_random_uuid(),
  week_start date not null,
  week_end date not null,
  report_html text,
  report_json jsonb,
  top_companies jsonb,  -- [{id, name, weight, summary}, ...]
  rising_stars jsonb,
  iconiq_matches jsonb,
  generated_at timestamptz default now(),
  unique(week_start)
);

-- User preferences / alerts
create table user_alerts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid,  -- Can link to Supabase Auth
  alert_type text,  -- 'threshold', 'category', 'keyword'
  config jsonb,  -- {"min_weight": 80} or {"category": "AI_ML"} or {"keywords": ["funding", "series b"]}
  delivery_method text default 'email',  -- 'email', 'slack', 'webhook'
  delivery_target text,  -- email address or webhook URL
  is_active boolean default true,
  created_at timestamptz default now()
);

-- ===========================================
-- INDEXES
-- ===========================================

-- Full-text search
create index idx_companies_search on companies using gin(search_vector);

-- Vector similarity (IVFFlat for speed, adjust lists based on data size)
create index idx_companies_embedding on companies
  using ivfflat(embedding vector_cosine_ops) with (lists = 100);
create index idx_mentions_embedding on mentions
  using ivfflat(embedding vector_cosine_ops) with (lists = 100);
create index idx_iconiq_embedding on iconiq_portfolio
  using ivfflat(embedding vector_cosine_ops) with (lists = 50);

-- Common query patterns
create index idx_companies_category on companies(category);
create index idx_companies_stage on companies(funding_stage);
create index idx_companies_arr on companies(arr_estimate);
create index idx_companies_active on companies(is_active) where is_active = true;
create index idx_scores_date on company_scores(score_date desc);
create index idx_scores_weight on company_scores(final_weight desc);
create index idx_scores_company_date on company_scores(company_id, score_date desc);
create index idx_mentions_company on mentions(company_id);
create index idx_mentions_source on mentions(source);
create index idx_mentions_date on mentions(published_at desc);
create index idx_raw_status on raw_scrapes(processing_status);
