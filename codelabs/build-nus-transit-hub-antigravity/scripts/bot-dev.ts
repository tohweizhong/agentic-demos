import * as dotenv from "dotenv";
import * as path from "path";

// Load .env.local first, fallback to .env
dotenv.config({ path: path.resolve(process.cwd(), ".env.local") });
dotenv.config({ path: path.resolve(process.cwd(), ".env") });

async function main() {
  const token = process.env.TELEGRAM_BOT_TOKEN;

  if (!token || token === "YOUR_TELEGRAM_BOT_TOKEN_HERE" || token.includes("YOUR_TELEGRAM_BOT_TOKEN")) {
    console.warn("\n=======================================================");
    console.warn("⚠️  TELEGRAM_BOT_TOKEN is missing or set to placeholder!");
    console.warn("To connect with Telegram, add your Bot token from @BotFather into .env.local");
    console.warn("Example: TELEGRAM_BOT_TOKEN=\"123456789:ABCdefGhIJKlmNoPQRstuVWXyz\"");
    console.warn("=======================================================\n");
    process.exit(0);
  }

  console.log("🤖 Initializing NUS Campus Transit Telegram Bot (Polling Mode)...");

  const { bot } = await import("../lib/bot");

  // Handle graceful shutdown
  const handleShutdown = async (signal: string) => {
    console.log(`\n🛑 Received ${signal}. Stopping bot gracefully...`);
    await bot.stop();
    process.exit(0);
  };

  process.once("SIGINT", () => handleShutdown("SIGINT"));
  process.once("SIGTERM", () => handleShutdown("SIGTERM"));

  try {
    const botInfo = await bot.api.getMe();
    console.log(`✅ Telegram Bot @${botInfo.username} (${botInfo.first_name}) is online and polling!`);
    console.log("Available bot commands: /start, /bus, /disruptions, /class\n");
    await bot.start();
  } catch (err: unknown) {
    console.error("❌ Failed to start Telegram bot:", err);
    process.exit(1);
  }
}

main();

