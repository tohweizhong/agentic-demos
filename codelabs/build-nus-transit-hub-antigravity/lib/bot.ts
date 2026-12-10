import { Bot, InlineKeyboard } from "grammy";
import { getShuttleService, getAnnouncements } from "./nextbus";
import { getSmartCommuteForModule } from "./nusmods";
import { ProcessedShuttle, UrgencyLevel } from "./types";

const rawToken = process.env.TELEGRAM_BOT_TOKEN;
const token =
  rawToken && rawToken.trim() !== "" && rawToken !== "YOUR_TELEGRAM_BOT_TOKEN_HERE"
    ? rawToken.trim()
    : "123456789:AAPlaceholderTokenForInitializationSafe000";

export const bot = new Bot(token);

export function getUrgencyEmoji(urgency: UrgencyLevel): string {
  switch (urgency) {
    case "green":
      return "🟢";
    case "yellow":
      return "🟡";
    case "red":
      return "🔴";
    default:
      return "⚪";
  }
}

export function formatShuttleEtaMessage(
  stopCode: string,
  caption: string,
  shuttles: ProcessedShuttle[]
): string {
  let message = `🚌 *Live Shuttle Arrivals: ${caption}* (\`${stopCode}\`)\n\n`;

  if (!shuttles || shuttles.length === 0) {
    message += `ℹ️ No shuttle services scheduled for this stop.\n`;
    return message;
  }

  const operatingShuttles = shuttles.filter((s) => s.isOperating);
  const nonOperatingShuttles = shuttles.filter((s) => !s.isOperating);

  if (operatingShuttles.length > 0) {
    for (const s of operatingShuttles) {
      const emoji = getUrgencyEmoji(s.urgency);
      const plate = s.plate ? ` (${s.plate})` : "";
      const next = s.nextEta && s.nextEta !== "-" ? ` | Next: ${s.nextEta}${s.nextPlate ? ` (${s.nextPlate})` : ""}` : "";
      message += `${emoji} *${s.route}*: ${s.eta}${plate}${next}\n`;
    }
  }

  if (nonOperatingShuttles.length > 0) {
    if (operatingShuttles.length > 0) message += `\n`;
    for (const s of nonOperatingShuttles) {
      message += `🔴 *${s.route}*: Off Service\n`;
    }
  }

  if (operatingShuttles.length === 0) {
    message += `\n🌙 *Shuttle buses are currently off-service for the night.*\nRegular service resumes from 07:00 AM on weekdays/Saturdays.\n`;
  } else {
    message += `\n_🟢 <=3 min | 🟡 4-8 min | 🔴 >8 min / Off Service_\n`;
  }

  return message;
}

export function getQuickStopKeyboard(): InlineKeyboard {
  return new InlineKeyboard()
    .text("🎓 UTown", "stop:UTOWN")
    .text("💻 COM 3", "stop:COM3")
    .row()
    .text("🚇 Kent Ridge MRT", "stop:KR-MRT")
    .text("📚 Central Library", "stop:CLB");
}

// /start command
bot.command("start", async (ctx) => {
  const welcomeText =
    `👋 *Welcome to NUS Campus Transit Bot!* 🚌\n\n` +
    `Your companion for real-time NUS shuttle bus arrivals, breakdown alerts, and smart commute directions.\n\n` +
    `*Commands:*\n` +
    `• \`/bus <stop>\` - View live arrival timings (e.g. \`/bus UTOWN\`, \`/bus COM3\`)\n` +
    `• \`/class <module>\` - Nearest stop & live buses for your lesson (e.g. \`/class CS2030S\`)\n` +
    `• \`/disruptions\` - View active transit advisories & vehicle breakdowns\n\n` +
    `👇 *Tap a popular stop to view arrivals instantly:*`;

  await ctx.reply(welcomeText, {
    parse_mode: "Markdown",
    reply_markup: getQuickStopKeyboard(),
  });
});

// /bus command
bot.command("bus", async (ctx) => {
  const rawArg = (ctx.match || "").trim().toUpperCase();

  if (!rawArg) {
    await ctx.reply(
      `ℹ️ *Please specify a bus stop code.*\n\nExample: \`/bus UTOWN\` or \`/bus COM3\`\n\nOr select one below:`,
      {
        parse_mode: "Markdown",
        reply_markup: getQuickStopKeyboard(),
      }
    );
    return;
  }

  // Normalize common stop nicknames
  let stopCode = rawArg;
  if (stopCode === "UT" || stopCode === "UTOWN") stopCode = "UTOWN";
  else if (stopCode === "COM" || stopCode === "COM3" || stopCode === "COM1" || stopCode === "COM2") stopCode = "COM3";
  else if (stopCode === "KR" || stopCode === "MRT" || stopCode === "KR-MRT" || stopCode === "KRMRT") stopCode = "KR-MRT";
  else if (stopCode === "CLB" || stopCode === "LIB" || stopCode === "LIBRARY") stopCode = "CLB";
  else if (stopCode === "LT27" || stopCode === "SCIENCE") stopCode = "LT27";
  else if (stopCode === "BIZ" || stopCode === "BIZ2") stopCode = "BIZ2";

  try {
    const { caption, shuttles } = await getShuttleService(stopCode);
    const msg = formatShuttleEtaMessage(stopCode, caption, shuttles);

    await ctx.reply(msg, {
      parse_mode: "Markdown",
      reply_markup: getQuickStopKeyboard(),
    });
  } catch (err) {
    console.error("Error in /bus command:", err);
    await ctx.reply(`⚠️ Could not retrieve bus timings for \`${stopCode}\`. Please verify the stop code.`, {
      parse_mode: "Markdown",
    });
  }
});

// /disruptions command
bot.command("disruptions", async (ctx) => {
  try {
    const announcements = await getAnnouncements();

    if (!announcements || announcements.length === 0) {
      await ctx.reply(`✅ *All Clear!* No active shuttle bus breakdowns or transit advisories currently reported.`, {
        parse_mode: "Markdown",
      });
      return;
    }

    let message = `🚨 *Active NUS Transit Advisories & Disruptions:*\n\n`;
    for (const a of announcements) {
      const affected = a.Affected_Service_Ids ? ` (Routes: \`${a.Affected_Service_Ids}\`)` : "";
      message += `⚠️ *Advisory #${a.ID}*${affected}\n${a.Text}\n\n`;
    }

    await ctx.reply(message, {
      parse_mode: "Markdown",
    });
  } catch (err) {
    console.error("Error in /disruptions command:", err);
    await ctx.reply(`⚠️ Could not retrieve transit announcements right now. Please try again later.`);
  }
});

// /class command
bot.command("class", async (ctx) => {
  const moduleCode = (ctx.match || "").trim().toUpperCase();

  if (!moduleCode) {
    await ctx.reply(
      `ℹ️ *Please provide a module code.*\n\nExample: \`/class CS2030S\` or \`/class MA1521\``,
      { parse_mode: "Markdown" }
    );
    return;
  }

  try {
    const commute = await getSmartCommuteForModule(moduleCode);

    if (!commute) {
      await ctx.reply(`❌ Could not find module *${moduleCode}* in AY2025/2026 NUSMods database.`, {
        parse_mode: "Markdown",
      });
      return;
    }

    const lessonInfo = commute.lesson
      ? `• *Type:* ${commute.lesson.lessonType} (${commute.lesson.classNo})\n• *Day & Time:* ${commute.lesson.day}, ${commute.lesson.startTime} - ${commute.lesson.endTime}`
      : `• *Lesson:* Timetable not listed`;

    let replyMsg =
      `🎓 *Smart Commute: ${commute.moduleCode}*\n` +
      `_${commute.title}_\n\n` +
      `📍 *Classroom:* \`${commute.venue}\`\n` +
      `${lessonInfo}\n` +
      `🚏 *Nearest Bus Stop:* *${commute.nearestStop.name}* (\`${commute.nearestStop.code}\`)\n\n` +
      formatShuttleEtaMessage(commute.nearestStop.code, commute.nearestStop.name, commute.shuttles);

    await ctx.reply(replyMsg, {
      parse_mode: "Markdown",
    });
  } catch (err) {
    console.error("Error in /class command:", err);
    await ctx.reply(`⚠️ Could not process commute for \`${moduleCode}\`. Please check the code and try again.`, {
      parse_mode: "Markdown",
    });
  }
});

// Callback queries for inline quick stop buttons
bot.on("callback_query:data", async (ctx) => {
  const data = ctx.callbackQuery.data;

  if (data.startsWith("stop:")) {
    const stopCode = data.replace("stop:", "");
    try {
      const { caption, shuttles } = await getShuttleService(stopCode);
      const msg = formatShuttleEtaMessage(stopCode, caption, shuttles);

      await ctx.answerCallbackQuery({ text: `Updated ${caption}` });
      await ctx.reply(msg, {
        parse_mode: "Markdown",
        reply_markup: getQuickStopKeyboard(),
      });
    } catch (err) {
      console.error("Error handling callback query:", err);
      await ctx.answerCallbackQuery({ text: "Error fetching timings" });
    }
  } else {
    await ctx.answerCallbackQuery();
  }
});
