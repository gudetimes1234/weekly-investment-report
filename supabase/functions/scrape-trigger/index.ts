// Edge function to trigger scraper runs
// This can be called from pg_cron or external schedulers

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

interface ScrapeRequest {
  source?: string;
  all?: boolean;
}

serve(async (req) => {
  // Handle CORS preflight
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  try {
    const { source, all } = await req.json() as ScrapeRequest;

    // Get the Python API URL from environment
    const apiUrl = Deno.env.get("PYTHON_API_URL") || "http://localhost:8000";

    let result;

    if (all) {
      // Trigger all scrapers
      const response = await fetch(`${apiUrl}/api/scrape`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      result = await response.json();
    } else if (source) {
      // Trigger specific scraper
      const response = await fetch(`${apiUrl}/api/scrape/${source}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      result = await response.json();
    } else {
      return new Response(
        JSON.stringify({ error: "Must specify 'source' or 'all'" }),
        {
          status: 400,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        }
      );
    }

    return new Response(JSON.stringify(result), {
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
