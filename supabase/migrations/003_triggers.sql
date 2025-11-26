-- ===========================================
-- AUTO-UPDATE TRIGGERS
-- ===========================================

-- Update updated_at timestamp
create or replace function update_updated_at()
returns trigger as $$
begin
  NEW.updated_at = now();
  return NEW;
end;
$$ language plpgsql;

create trigger companies_updated_at
  before update on companies
  for each row execute function update_updated_at();

-- Auto-calculate data quality on insert/update
create or replace function auto_calculate_data_quality()
returns trigger as $$
begin
  NEW.data_quality_score := calculate_data_quality(NEW.id);
  return NEW;
end;
$$ language plpgsql;

-- Note: This trigger runs AFTER insert, then updates
create or replace function trigger_data_quality()
returns trigger as $$
begin
  update companies
  set data_quality_score = (select calculate_data_quality(NEW.id))
  where id = NEW.id;
  return NEW;
end;
$$ language plpgsql;

create trigger companies_data_quality
  after insert or update on companies
  for each row execute function trigger_data_quality();

-- ===========================================
-- ALERT TRIGGERS
-- ===========================================

-- Notify on high-weight company
create or replace function notify_high_weight_company()
returns trigger as $$
declare
  v_company record;
  v_payload jsonb;
begin
  if NEW.final_weight >= 80 then
    select name, category, arr_estimate into v_company
    from companies where id = NEW.company_id;

    v_payload := jsonb_build_object(
      'type', 'high_weight_alert',
      'company_id', NEW.company_id,
      'company_name', v_company.name,
      'category', v_company.category,
      'weight', NEW.final_weight,
      'score_date', NEW.score_date
    );

    -- Send to Slack via pg_net (configure webhook URL in secrets)
    perform net.http_post(
      url := current_setting('app.slack_webhook_url', true),
      body := jsonb_build_object(
        'text', format('🚀 High Priority Startup: %s (Weight: %s)', v_company.name, round(NEW.final_weight::numeric, 1)),
        'blocks', jsonb_build_array(
          jsonb_build_object(
            'type', 'section',
            'text', jsonb_build_object(
              'type', 'mrkdwn',
              'text', format('*%s* just hit a weight of *%s*\nCategory: %s | ARR: $%sM',
                v_company.name,
                round(NEW.final_weight::numeric, 1),
                v_company.category,
                v_company.arr_estimate
              )
            )
          )
        )
      )::text,
      headers := '{"Content-Type": "application/json"}'::jsonb
    );
  end if;

  return NEW;
end;
$$ language plpgsql;

create trigger on_high_weight_score
  after insert on company_scores
  for each row execute function notify_high_weight_company();

-- Notify on new funding mention
create or replace function notify_funding_mention()
returns trigger as $$
declare
  v_company record;
begin
  if NEW.mention_type = 'funding' then
    select name into v_company from companies where id = NEW.company_id;

    perform net.http_post(
      url := current_setting('app.slack_webhook_url', true),
      body := jsonb_build_object(
        'text', format('💰 Funding News: %s - %s', v_company.name, NEW.headline)
      )::text,
      headers := '{"Content-Type": "application/json"}'::jsonb
    );
  end if;

  return NEW;
end;
$$ language plpgsql;

create trigger on_funding_mention
  after insert on mentions
  for each row execute function notify_funding_mention();

-- ===========================================
-- REALTIME SUBSCRIPTIONS
-- ===========================================

-- Enable realtime for key tables
alter publication supabase_realtime add table company_scores;
alter publication supabase_realtime add table mentions;
alter publication supabase_realtime add table scrape_logs;
