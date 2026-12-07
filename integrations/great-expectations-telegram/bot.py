import asyncio
import logging
import os

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, filters

from validate_taxi import DEFAULT_CSV, quality_report


DEMO_CSV = DEFAULT_CSV.with_name("fact_taxi_daily_2024_02_demo.csv")
HELP = (
    "NYC Taxi Data Quality\n"
    "/quality - check the February 2024 export\n"
    "/quality_demo - check a test copy with an intentional duplicate"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(HELP)


async def quality(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.args not in ([], ["demo"]):
        await update.effective_message.reply_text(HELP)
        return

    command = update.effective_message.text.split(maxsplit=1)[0].split("@", 1)[0].lower()
    is_demo = command == "/quality_demo" or context.args == ["demo"]
    csv_path = DEMO_CSV if is_demo else DEFAULT_CSV
    try:
        _, report = await asyncio.to_thread(quality_report, csv_path)
    except Exception:
        logging.exception("Quality check failed to run for %s", csv_path.name)
        await update.effective_message.reply_text(
            "Could not run the check. See the local terminal for details."
        )
        return

    await update.effective_message.reply_text(report)


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN before starting the bot.")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start, filters.ChatType.PRIVATE))
    app.add_handler(
        CommandHandler(["quality", "quality_demo"], quality, filters.ChatType.PRIVATE)
    )

    print("Bot is running. Send /quality in Telegram.")
    app.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()