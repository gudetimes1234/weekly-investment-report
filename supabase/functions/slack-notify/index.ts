// Edge function to send Slack notifications
// Called by database triggers via pg_net or directly

import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

interface SlackNotification {
  type: "high_weight" | "funding" | "weekly_report" | "custom";
  company_name?: string;
  company_id?: string;
  weight?: number;
  headline?: string;
  message?: string;
  url?: string;
}

serve(async (req) => {
  // Handle CORS preflight
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }

  try {
    const webhookUrl = Deno.env.get("SLACK_WEBHOOK_URL");
    if (!webhookUrl) {
      return new Response(
        JSON.stringify({ error: "Slack webhook URL not configured" }),
        {
          status: 500,
          headers: { ...corsHeaders, "Content-Type": "application/json" },
        }
      );
    }

    const notification: SlackNotification = await req.json();

    let slackMessage: any;

    switch (notification.type) {
      case "high_weight":
        slackMessage = {
          text: `🚀 High Priority Startup: ${notification.company_name} (Weight: ${notification.weight})`,
          blocks: [
            {
              type: "header",
              text: {
                type: "plain_text",
                text: "🚀 High Priority Startup Alert",
              },
            },
            {
              type: "section",
              text: {
                type: "mrkdwn",
                text: `*${notification.company_name}* just hit a weight score of *${notification.weight?.toFixed(1)}*`,
              },
            },
            {
              type: "actions",
              elements: [
                {
                  type: "button",
                  text: {
                    type: "plain_text",
                    text: "View Details",
                  },
                  url: notification.url || `https://app.example.com/company/${notification.company_id}`,
                },
              ],
            },
          ],
        };
        break;

      case "funding":
        slackMessage = {
          text: `💰 Funding News: ${notification.company_name} - ${notification.headline}`,
          blocks: [
            {
              type: "header",
              text: {
                type: "plain_text",
                text: "💰 Funding News",
              },
            },
            {
              type: "section",
              text: {
                type: "mrkdwn",
                text: `*${notification.company_name}*\n${notification.headline}`,
              },
            },
            ...(notification.url
              ? [
                  {
                    type: "context",
                    elements: [
                      {
                        type: "mrkdwn",
                        text: `<${notification.url}|Read more>`,
                      },
                    ],
                  },
                ]
              : []),
          ],
        };
        break;

      case "weekly_report":
        slackMessage = {
          text: "📊 Weekly Investment Report is ready!",
          blocks: [
            {
              type: "header",
              text: {
                type: "plain_text",
                text: "📊 Weekly Investment Report",
              },
            },
            {
              type: "section",
              text: {
                type: "mrkdwn",
                text: notification.message || "Your weekly startup intelligence report is now available.",
              },
            },
            {
              type: "actions",
              elements: [
                {
                  type: "button",
                  text: {
                    type: "plain_text",
                    text: "View Report",
                  },
                  url: notification.url || "https://app.example.com/weekly-report",
                  style: "primary",
                },
              ],
            },
          ],
        };
        break;

      case "custom":
        slackMessage = {
          text: notification.message || "Notification from ICONIQ Startup Intelligence",
          blocks: [
            {
              type: "section",
              text: {
                type: "mrkdwn",
                text: notification.message || "No message provided",
              },
            },
          ],
        };
        break;

      default:
        return new Response(
          JSON.stringify({ error: "Invalid notification type" }),
          {
            status: 400,
            headers: { ...corsHeaders, "Content-Type": "application/json" },
          }
        );
    }

    // Send to Slack
    const response = await fetch(webhookUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(slackMessage),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`Slack API error: ${errorText}`);
    }

    return new Response(
      JSON.stringify({ success: true }),
      {
        headers: { ...corsHeaders, "Content-Type": "application/json" },
      }
    );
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
