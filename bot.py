#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════╗
║   🤖 AI CONTENT MASTER BOT — Telegram Edition v1.0          ║
║   YouTube Automation + Threads AutoResponder + Dashboard     ║
║   by Skilled Builder | Gumloop AI | 2026                     ║
╚══════════════════════════════════════════════════════════════╝
"""

import asyncio
import logging
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ConversationHandler,
)

from config import Config
from database.db import Database
from handlers.start     import StartHandler
from handlers.youtube   import YouTubeHandler
from handlers.threads   import ThreadsHandler
from handlers.settings  import SettingsHandler
from handlers.admin     import AdminHandler

# ── Логирование ──────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)7s | %(name)s | %(message)s",
    level=logging.INFO,
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/bot.log", encoding="utf-8"),
    ]
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("Bot")

# ── Состояния ConversationHandler ────────────────────
(
    WAIT_TOPIC, WAIT_NICHE, WAIT_COUNT,
    WAIT_OPENAI_KEY, WAIT_ELEVENLABS_KEY,
    WAIT_YT_CONFIRM, WAIT_THREADS_REPLY,
    WAIT_THREADS_KEYWORD, WAIT_CUSTOM_REPLY,
) = range(9)


async def error_handler(update: object, context) -> None:
    logger.error("Exception:", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text(
            "⚠️ Произошла ошибка. Попробуй снова или напиши /start"
        )


def main():
    cfg = Config()
    Path("logs").mkdir(exist_ok=True)
    Path("data").mkdir(exist_ok=True)

    if not cfg.TELEGRAM_TOKEN:
        print("❌ Укажи TELEGRAM_TOKEN в .env или config.py!")
        return

    # База данных
    db = Database("data/bot.db")
    db.init()

    # Handlers
    start_h    = StartHandler(cfg, db)
    youtube_h  = YouTubeHandler(cfg, db)
    threads_h  = ThreadsHandler(cfg, db)
    settings_h = SettingsHandler(cfg, db)
    admin_h    = AdminHandler(cfg, db)

    # Приложение
    app = Application.builder().token(cfg.TELEGRAM_TOKEN).build()

    # ── ConversationHandler — YouTube Pipeline ──
    youtube_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(youtube_h.start_pipeline, pattern="^yt_run$"),
            CallbackQueryHandler(youtube_h.custom_topic,   pattern="^yt_topic$"),
        ],
        states={
            WAIT_TOPIC: [MessageHandler(filters.TEXT & ~filters.COMMAND, youtube_h.receive_topic)],
            WAIT_COUNT: [CallbackQueryHandler(youtube_h.receive_count, pattern="^yt_count_")],
        },
        fallbacks=[CommandHandler("cancel", start_h.cancel)],
        per_chat=True,
    )

    # ── ConversationHandler — Threads ──
    threads_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(threads_h.add_keyword, pattern="^th_add_kw$"),
            CallbackQueryHandler(threads_h.set_custom_reply, pattern="^th_custom_reply$"),
        ],
        states={
            WAIT_THREADS_KEYWORD: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, threads_h.receive_keyword)
            ],
            WAIT_CUSTOM_REPLY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, threads_h.receive_custom_reply)
            ],
        },
        fallbacks=[CommandHandler("cancel", start_h.cancel)],
        per_chat=True,
    )

    # ── ConversationHandler — Settings ──
    settings_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(settings_h.ask_openai,     pattern="^set_openai$"),
            CallbackQueryHandler(settings_h.ask_elevenlabs, pattern="^set_elevenlabs$"),
            CallbackQueryHandler(settings_h.ask_yt_secrets, pattern="^set_yt_secrets$"),
            CallbackQueryHandler(settings_h.ask_threads_token, pattern="^set_threads_token$"),
        ],
        states={
            WAIT_OPENAI_KEY:    [MessageHandler(filters.TEXT & ~filters.COMMAND, settings_h.save_openai)],
            WAIT_ELEVENLABS_KEY:[MessageHandler(filters.TEXT & ~filters.COMMAND, settings_h.save_elevenlabs)],
            WAIT_THREADS_REPLY: [MessageHandler(filters.TEXT & ~filters.COMMAND, settings_h.save_threads_token)],
        },
        fallbacks=[CommandHandler("cancel", start_h.cancel)],
        per_chat=True,
    )

    # ── Регистрация handlers ──
    app.add_handler(CommandHandler("start",     start_h.start))
    app.add_handler(CommandHandler("help",      start_h.help))
    app.add_handler(CommandHandler("dashboard", start_h.dashboard))
    app.add_handler(CommandHandler("cancel",    start_h.cancel))
    app.add_handler(CommandHandler("admin",     admin_h.panel))

    app.add_handler(youtube_conv)
    app.add_handler(threads_conv)
    app.add_handler(settings_conv)

    # Главное меню кнопки
    app.add_handler(CallbackQueryHandler(start_h.main_menu,      pattern="^main_menu$"))
    app.add_handler(CallbackQueryHandler(youtube_h.menu,         pattern="^yt_menu$"))
    app.add_handler(CallbackQueryHandler(youtube_h.dashboard,    pattern="^yt_dash$"))
    app.add_handler(CallbackQueryHandler(youtube_h.history,      pattern="^yt_history$"))
    app.add_handler(CallbackQueryHandler(youtube_h.select_niche, pattern="^yt_niche$"))
    app.add_handler(CallbackQueryHandler(youtube_h.set_niche,    pattern="^niche_"))
    app.add_handler(CallbackQueryHandler(threads_h.menu,         pattern="^th_menu$"))
    app.add_handler(CallbackQueryHandler(threads_h.toggle,       pattern="^th_toggle$"))
    app.add_handler(CallbackQueryHandler(threads_h.list_keywords,pattern="^th_keywords$"))
    app.add_handler(CallbackQueryHandler(threads_h.del_keyword,  pattern="^th_del_"))
    app.add_handler(CallbackQueryHandler(threads_h.stats,        pattern="^th_stats$"))
    app.add_handler(CallbackQueryHandler(threads_h.test_reply,   pattern="^th_test$"))
    app.add_handler(CallbackQueryHandler(settings_h.menu,        pattern="^settings$"))
    app.add_handler(CallbackQueryHandler(settings_h.select_voice,pattern="^set_voice$"))
    app.add_handler(CallbackQueryHandler(settings_h.save_voice,  pattern="^voice_"))
    app.add_handler(CallbackQueryHandler(settings_h.select_niche,pattern="^set_niche$"))
    app.add_handler(CallbackQueryHandler(settings_h.select_color,pattern="^set_color$"))
    app.add_handler(CallbackQueryHandler(settings_h.save_color,  pattern="^color_"))
    app.add_handler(CallbackQueryHandler(admin_h.stats,          pattern="^admin_stats$"))
    app.add_handler(CallbackQueryHandler(admin_h.broadcast,      pattern="^admin_broadcast$"))

    app.add_error_handler(error_handler)

    logger.info("🚀 Бот запущен!")
    print("=" * 55)
    print("  🤖 AI CONTENT MASTER BOT — ЗАПУЩЕН")
    print("  📱 Telegram: t.me/YourBotUsername")
    print("=" * 55)

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
