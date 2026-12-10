import { webhookCallback } from "grammy";
import { bot } from "../../../lib/bot";

export const dynamic = "force-dynamic";

export async function POST(req: Request) {
  const token = process.env.TELEGRAM_BOT_TOKEN;
  if (!token || token === "YOUR_TELEGRAM_BOT_TOKEN_HERE") {
    return new Response(
      JSON.stringify({
        error: "TELEGRAM_BOT_TOKEN is not configured in environment.",
      }),
      { status: 500, headers: { "Content-Type": "application/json" } }
    );
  }

  try {
    const handler = webhookCallback(bot, "std/http");
    return await handler(req);
  } catch (err) {
    console.error("Error executing Telegram webhook handler:", err);
    return new Response("Internal Server Error", { status: 500 });
  }
}

export async function GET() {
  return new Response(
    JSON.stringify({
      status: "online",
      description: "NUS Campus Transit Bot Webhook Handler",
      timestamp: new Date().toISOString(),
    }),
    {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }
  );
}

