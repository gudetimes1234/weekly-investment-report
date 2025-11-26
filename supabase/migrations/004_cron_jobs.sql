-- ===========================================
-- SCHEDULED JOBS (pg_cron)
-- ===========================================

-- Daily: Recalculate all scores at 4 AM UTC
select cron.schedule(
  'daily-score-refresh',
  '0 4 * * *',
  $$
    -- Only score companies with sufficient data
    insert into company_scores (
      company_id,
      score_date,
      base_weight,
      trend_multiplier,
      final_weight,
      factors
    )
    select
      c.id,
      current_date,
      (calculate_heuristic_weight(c.id)).heuristic_weight,
      calculate_trend_multiplier(c.id, (calculate_heuristic_weight(c.id)).heuristic_weight),
      (calculate_heuristic_weight(c.id)).heuristic_weight * calculate_trend_multiplier(c.id, (calculate_heuristic_weight(c.id)).heuristic_weight),
      (calculate_heuristic_weight(c.id)).factors
    from companies c
    where c.is_active = true
      and c.arr_estimate >= 10
      and c.data_quality_score > 0.3
    on conflict (company_id, score_date) do update
    set base_weight = excluded.base_weight,
        trend_multiplier = excluded.trend_multiplier,
        final_weight = excluded.final_weight,
        factors = excluded.factors;
  $$
);

-- Weekly: Generate weekly report (Monday 6 AM UTC)
select cron.schedule(
  'weekly-report-generation',
  '0 6 * * 1',
  $$
    insert into weekly_reports (week_start, week_end, top_companies, rising_stars, iconiq_matches)
    select
      current_date - interval '7 days',
      current_date,
      (
        select jsonb_agg(row_to_json(t))
        from (
          select c.id, c.name, c.category, c.arr_estimate, cs.final_weight, c.llm_summary
          from company_scores cs
          join companies c on c.id = cs.company_id
          where cs.score_date = current_date - 1
          order by cs.final_weight desc
          limit 10
        ) t
      ),
      (
        select jsonb_agg(row_to_json(t))
        from (
          select c.id, c.name, cs.trend_multiplier
          from company_scores cs
          join companies c on c.id = cs.company_id
          where cs.score_date = current_date - 1
          order by cs.trend_multiplier desc
          limit 5
        ) t
      ),
      (
        select jsonb_agg(row_to_json(t))
        from (
          select c.id, c.name, c.iconiq_similar_to, c.iconiq_similarity_score
          from companies c
          where c.iconiq_similarity_score > 0.7
          order by c.iconiq_similarity_score desc
          limit 10
        ) t
      );
  $$
);

-- Daily: Clean up old raw scrapes (keep 7 days)
select cron.schedule(
  'cleanup-raw-scrapes',
  '0 5 * * *',
  $$
    delete from raw_scrapes
    where created_at < now() - interval '7 days'
    and processing_status = 'processed';
  $$
);

-- Hourly: Update ICONIQ similarity scores for new companies
select cron.schedule(
  'update-iconiq-similarity',
  '0 * * * *',
  $$
    update companies c
    set
      iconiq_similar_to = similar.name,
      iconiq_similarity_score = similar.score
    from (
      select
        c2.id as company_id,
        ip.name,
        1 - (c2.embedding <=> ip.embedding) as score
      from companies c2
      cross join lateral (
        select name, embedding
        from iconiq_portfolio
        where embedding is not null
        order by embedding <=> c2.embedding
        limit 1
      ) ip
      where c2.embedding is not null
        and c2.iconiq_similarity_score is null
    ) similar
    where c.id = similar.company_id;
  $$
);
