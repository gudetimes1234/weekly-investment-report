// Edge function to generate weekly reports
// Called by pg_cron every Monday morning

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

serve(async (req) => {
  // Handle CORS preflight
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  try {
    const supabaseUrl = Deno.env.get("SUPABASE_URL")!;
    const supabaseKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const supabase = createClient(supabaseUrl, supabaseKey);

    const today = new Date();
    const weekStart = new Date(today);
    weekStart.setDate(today.getDate() - 7);

    // Get top companies
    const { data: topCompanies, error: topError } = await supabase
      .from("company_scores")
      .select(`
        final_weight,
        trend_multiplier,
        factors,
        companies!inner(
          id, name, category, arr_estimate, llm_summary,
          iconiq_similar_to, iconiq_similarity_score
        )
      `)
      .order("final_weight", { ascending: false })
      .limit(10);

    if (topError) throw topError;

    // Get rising stars (highest trend multipliers)
    const { data: risingStars, error: risingError } = await supabase
      .from("company_scores")
      .select(`
        trend_multiplier,
        companies!inner(id, name, category)
      `)
      .order("trend_multiplier", { ascending: false })
      .limit(5);

    if (risingError) throw risingError;

    // Get ICONIQ matches
    const { data: iconiqMatches, error: iconiqError } = await supabase
      .from("companies")
      .select("id, name, iconiq_similar_to, iconiq_similarity_score")
      .gt("iconiq_similarity_score", 0.7)
      .order("iconiq_similarity_score", { ascending: false })
      .limit(10);

    if (iconiqError) throw iconiqError;

    // Format for report
    const formattedTop = topCompanies?.map((item: any) => ({
      id: item.companies.id,
      name: item.companies.name,
      category: item.companies.category,
      arr_estimate: item.companies.arr_estimate,
      final_weight: item.final_weight,
      llm_summary: item.companies.llm_summary,
    })) || [];

    const formattedRising = risingStars?.map((item: any) => ({
      id: item.companies.id,
      name: item.companies.name,
      trend_multiplier: item.trend_multiplier,
    })) || [];

    const formattedIconiq = iconiqMatches?.map((item: any) => ({
      id: item.id,
      name: item.name,
      iconiq_similar_to: item.iconiq_similar_to,
      iconiq_similarity_score: item.iconiq_similarity_score,
    })) || [];

    // Insert the report
    const { data: report, error: insertError } = await supabase
      .from("weekly_reports")
      .insert({
        week_start: weekStart.toISOString().split("T")[0],
        week_end: today.toISOString().split("T")[0],
        top_companies: formattedTop,
        rising_stars: formattedRising,
        iconiq_matches: formattedIconiq,
        report_json: {
          generated_by: "edge_function",
          total_companies_analyzed: formattedTop.length,
        },
      })
      .select()
      .single();

    if (insertError) throw insertError;

    // Optionally trigger Python API to generate LLM summary
    const apiUrl = Deno.env.get("PYTHON_API_URL");
    if (apiUrl) {
      try {
        await fetch(`${apiUrl}/api/reports/generate-summary/${report.id}`, {
          method: "POST",
        });
      } catch (e) {
        console.error("Failed to trigger LLM summary:", e);
      }
    }

    return new Response(JSON.stringify({ success: true, report }), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (error) {
    return new Response(
      JSON.stringify({ error: error.message }),
      {
        status: 500,
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      }
    );
  }
});
