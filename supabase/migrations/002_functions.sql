-- ===========================================
-- SEMANTIC SEARCH FUNCTIONS
-- ===========================================

-- Find similar companies using vector similarity
create or replace function find_similar_companies(
  query_embedding vector(384),
  match_count int default 10,
  min_similarity float default 0.5
)
returns table(
  id uuid,
  name text,
  category text,
  description text,
  similarity float
)
language sql stable as $$
  select
    c.id,
    c.name,
    c.category,
    c.description,
    1 - (c.embedding <=> query_embedding) as similarity
  from companies c
  where c.is_active = true
    and c.embedding is not null
    and 1 - (c.embedding <=> query_embedding) > min_similarity
  order by c.embedding <=> query_embedding
  limit match_count;
$$;

-- Find companies similar to ICONIQ portfolio company
create or replace function find_iconiq_similar(
  iconiq_company_name text,
  match_count int default 10
)
returns table(
  id uuid,
  name text,
  category text,
  arr_estimate int,
  similarity float
)
language sql stable as $$
  with iconiq as (
    select embedding from iconiq_portfolio
    where normalized_name = lower(replace(iconiq_company_name, ' ', ''))
    limit 1
  )
  select
    c.id,
    c.name,
    c.category,
    c.arr_estimate,
    1 - (c.embedding <=> iconiq.embedding) as similarity
  from companies c, iconiq
  where c.is_active = true
    and c.embedding is not null
    and c.name != iconiq_company_name
  order by c.embedding <=> iconiq.embedding
  limit match_count;
$$;

-- Hybrid search: full-text + semantic
create or replace function hybrid_search(
  search_query text,
  query_embedding vector(384),
  match_count int default 20,
  text_weight float default 0.5,
  semantic_weight float default 0.5
)
returns table(
  id uuid,
  name text,
  category text,
  description text,
  text_rank float,
  semantic_rank float,
  combined_rank float
)
language sql stable as $$
  with text_results as (
    select
      id,
      ts_rank(search_vector, plainto_tsquery('english', search_query)) as text_rank
    from companies
    where search_vector @@ plainto_tsquery('english', search_query)
  ),
  semantic_results as (
    select
      id,
      1 - (embedding <=> query_embedding) as semantic_rank
    from companies
    where embedding is not null
  )
  select
    c.id,
    c.name,
    c.category,
    c.description,
    coalesce(t.text_rank, 0) as text_rank,
    coalesce(s.semantic_rank, 0) as semantic_rank,
    (coalesce(t.text_rank, 0) * text_weight + coalesce(s.semantic_rank, 0) * semantic_weight) as combined_rank
  from companies c
  left join text_results t on c.id = t.id
  left join semantic_results s on c.id = s.id
  where c.is_active = true
    and (t.id is not null or s.semantic_rank > 0.3)
  order by combined_rank desc
  limit match_count;
$$;

-- ===========================================
-- SCORING FUNCTIONS
-- ===========================================

-- Calculate heuristic base weight (non-LLM factors)
create or replace function calculate_heuristic_weight(p_company_id uuid)
returns table(
  heuristic_weight float,
  factors jsonb
)
language plpgsql stable as $$
declare
  v_company record;
  v_mentions_30d int;
  v_mentions_7d int;
  v_weight float := 0;
  v_factors jsonb := '{}';
begin
  -- Get company data
  select * into v_company from companies where id = p_company_id;

  -- ARR Score (25 points max)
  if v_company.arr_estimate >= 100 then
    v_weight := v_weight + 25;
    v_factors := v_factors || '{"arr": 25}';
  elsif v_company.arr_estimate >= 50 then
    v_weight := v_weight + 20;
    v_factors := v_factors || '{"arr": 20}';
  elsif v_company.arr_estimate >= 25 then
    v_weight := v_weight + 15;
    v_factors := v_factors || '{"arr": 15}';
  elsif v_company.arr_estimate >= 10 then
    v_weight := v_weight + 10;
    v_factors := v_factors || '{"arr": 10}';
  else
    v_factors := v_factors || '{"arr": 0}';
  end if;

  -- Funding recency (10 points max)
  if v_company.last_funding_date > current_date - interval '6 months' then
    v_weight := v_weight + 10;
    v_factors := v_factors || '{"funding_recency": 10}';
  elsif v_company.last_funding_date > current_date - interval '12 months' then
    v_weight := v_weight + 5;
    v_factors := v_factors || '{"funding_recency": 5}';
  else
    v_factors := v_factors || '{"funding_recency": 0}';
  end if;

  -- Data quality (5 points max)
  v_weight := v_weight + coalesce(v_company.data_quality_score, 0) * 5;
  v_factors := v_factors || jsonb_build_object('data_quality', coalesce(v_company.data_quality_score, 0) * 5);

  -- Recent mentions momentum (10 points max)
  select count(*) into v_mentions_30d from mentions
  where company_id = p_company_id and published_at > now() - interval '30 days';

  select count(*) into v_mentions_7d from mentions
  where company_id = p_company_id and published_at > now() - interval '7 days';

  -- More recent mentions = more momentum
  v_weight := v_weight + least(10, v_mentions_7d * 3 + v_mentions_30d * 0.5);
  v_factors := v_factors || jsonb_build_object(
    'mentions_momentum', least(10, v_mentions_7d * 3 + v_mentions_30d * 0.5),
    'mentions_7d', v_mentions_7d,
    'mentions_30d', v_mentions_30d
  );

  -- ICONIQ similarity bonus (10 points max)
  if v_company.iconiq_similarity_score > 0.8 then
    v_weight := v_weight + 10;
    v_factors := v_factors || '{"iconiq_fit": 10}';
  elsif v_company.iconiq_similarity_score > 0.6 then
    v_weight := v_weight + 5;
    v_factors := v_factors || '{"iconiq_fit": 5}';
  else
    v_factors := v_factors || '{"iconiq_fit": 0}';
  end if;

  return query select v_weight, v_factors;
end;
$$;

-- Calculate trend multiplier based on score history
create or replace function calculate_trend_multiplier(
  p_company_id uuid,
  p_current_weight float
)
returns float
language plpgsql stable as $$
declare
  v_avg_weight float;
  v_multiplier float;
begin
  -- Get 4-week average
  select coalesce(avg(final_weight), p_current_weight) into v_avg_weight
  from company_scores
  where company_id = p_company_id
    and score_date > current_date - interval '28 days';

  -- Calculate multiplier (1.0 to 1.5)
  if v_avg_weight > 0 then
    v_multiplier := 1.0 + ((p_current_weight - v_avg_weight) / v_avg_weight) * 0.5;
    v_multiplier := greatest(1.0, least(1.5, v_multiplier));
  else
    v_multiplier := 1.0;
  end if;

  return v_multiplier;
end;
$$;

-- Combine LLM scores with heuristic scores
create or replace function calculate_final_score(
  p_company_id uuid,
  p_llm_market float,
  p_llm_team float,
  p_llm_product float,
  p_llm_traction float,
  p_llm_risk float,
  p_llm_iconiq_fit float
)
returns table(
  base_weight float,
  trend_multiplier float,
  final_weight float,
  all_factors jsonb
)
language plpgsql as $$
declare
  v_heuristic record;
  v_llm_weight float;
  v_base float;
  v_trend float;
  v_factors jsonb;
begin
  -- Get heuristic scores
  select * into v_heuristic from calculate_heuristic_weight(p_company_id);

  -- Calculate LLM composite (40 points max)
  -- Weight: market 25%, team 25%, product 20%, traction 20%, risk -10%
  v_llm_weight := (
    (p_llm_market * 0.25) +
    (p_llm_team * 0.25) +
    (p_llm_product * 0.20) +
    (p_llm_traction * 0.20) +
    (p_llm_iconiq_fit * 0.10) -
    (p_llm_risk * 0.10)
  ) * 0.4;  -- Scale to 40 points

  v_llm_weight := greatest(0, least(40, v_llm_weight));

  -- Combine: 60% heuristic, 40% LLM
  v_base := v_heuristic.heuristic_weight + v_llm_weight;

  -- Get trend multiplier
  v_trend := calculate_trend_multiplier(p_company_id, v_base);

  -- Build factors JSON
  v_factors := v_heuristic.factors || jsonb_build_object(
    'llm_market', p_llm_market,
    'llm_team', p_llm_team,
    'llm_product', p_llm_product,
    'llm_traction', p_llm_traction,
    'llm_risk', p_llm_risk,
    'llm_iconiq_fit', p_llm_iconiq_fit,
    'llm_composite', v_llm_weight
  );

  return query select v_base, v_trend, v_base * v_trend, v_factors;
end;
$$;

-- ===========================================
-- DATA QUALITY FUNCTION
-- ===========================================

create or replace function calculate_data_quality(p_company_id uuid)
returns float
language plpgsql as $$
declare
  v_company record;
  v_score float := 0;
  v_max_score float := 0;
begin
  select * into v_company from companies where id = p_company_id;

  -- Check each field (weighted by importance)
  v_max_score := 100;

  if v_company.name is not null then v_score := v_score + 10; end if;
  if v_company.description is not null and length(v_company.description) > 50 then v_score := v_score + 10; end if;
  if v_company.website_url is not null then v_score := v_score + 5; end if;
  if v_company.founded_year is not null then v_score := v_score + 5; end if;
  if v_company.funding_stage is not null then v_score := v_score + 10; end if;
  if v_company.arr_estimate is not null then v_score := v_score + 15; end if;
  if v_company.employee_count is not null then v_score := v_score + 5; end if;
  if v_company.headquarters is not null then v_score := v_score + 5; end if;
  if v_company.category is not null then v_score := v_score + 5; end if;
  if jsonb_array_length(coalesce(v_company.c_suite, '[]')) > 0 then v_score := v_score + 10; end if;
  if jsonb_array_length(coalesce(v_company.customers, '[]')) > 0 then v_score := v_score + 10; end if;
  if jsonb_array_length(coalesce(v_company.investors, '[]')) > 0 then v_score := v_score + 5; end if;
  if v_company.embedding is not null then v_score := v_score + 5; end if;

  return v_score / v_max_score;
end;
$$;

-- ===========================================
-- DEDUPLICATION FUNCTION
-- ===========================================

create or replace function find_duplicate_companies(
  p_name text,
  p_embedding vector(384) default null,
  p_threshold float default 0.85
)
returns table(
  id uuid,
  name text,
  similarity_type text,
  similarity_score float
)
language plpgsql stable as $$
begin
  return query
  -- Name-based similarity
  select
    c.id,
    c.name,
    'name'::text as similarity_type,
    similarity(lower(c.name), lower(p_name))::float as similarity_score
  from companies c
  where similarity(lower(c.name), lower(p_name)) > p_threshold

  union all

  -- Embedding-based similarity (if provided)
  select
    c.id,
    c.name,
    'semantic'::text as similarity_type,
    (1 - (c.embedding <=> p_embedding))::float as similarity_score
  from companies c
  where p_embedding is not null
    and c.embedding is not null
    and 1 - (c.embedding <=> p_embedding) > p_threshold

  order by similarity_score desc;
end;
$$;
