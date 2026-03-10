#!/usr/bin/env python3
"""
🚀 WEBHOOK VERSION — для деплоя на Koyeb
Вместо polling используем webhook через FastAPI
Koyeb даёт HTTPS URL → Telegram шлёт обновления на него
"""

import os
import logging
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request, Response
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ConversationHandler

from config import Config
from database.db import Database
from handlers.start    import StartHandler
from handlers.youtube  import YouTubeHandler
from handlers.threads  import ThreadsHandler
from handlers.settings import SettingsHandler
from handlers.admin    import AdminHandler

# ── Логирование ──────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s | %(levelname)7s | %(name)s | %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("BotWebhook")

# ── Состояния ────────────────────────────────────────
WAIT_TOPIC          = 0
WAIT_COUNT          = 2
WAIT_OPENAI_KEY     = 3
WAIT_ELEVENLABS_KEY = 4
WAIT_THREADS_REPLY  = 5
WAIT_THREADS_KEYWORD= 4
WAIT_CUSTOM_REPLY   = 8


# ── Глобальные объекты ───────────────────────────────
cfg = Config()
Path("logs").mkdir(exist_ok=True)
Path("data").mkdir(exist_ok=True)

db         = Database("data/bot.db")
db.init()

start_h    = StartHandler(cfg, db)
youtube_h  = YouTubeHandler(cfg, db)
threads_h  = ThreadsHandler(cfg, db)
settings_h = SettingsHandler(cfg, db)
admin_h    = AdminHandler(cfg, db)


def build_application() -> Application:
    """Собирает Application с handlers"""
    app = Application.builder().token(cfg.TELEGRAM_TOKEN).build()

    # ConversationHandlers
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
    )

    threads_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(threads_h.add_keyword,       pattern="^th_add_kw$"),
            CallbackQueryHandler(threads_h.set_custom_reply,  pattern="^th_custom_reply$"),
        ],
        states={
            WAIT_THREADS_KEYWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, threads_h.receive_keyword)],
            WAIT_CUSTOM_REPLY:    [MessageHandler(filters.TEXT & ~filters.COMMAND, threads_h.receive_custom_reply)],
        },
        fallbacks=[CommandHandler("cancel", start_h.cancel)],
    )

    settings_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(settings_h.ask_openai,        pattern="^set_openai$"),
            CallbackQueryHandler(settings_h.ask_elevenlabs,    pattern="^set_elevenlabs$"),
            CallbackQueryHandler(settings_h.ask_threads_token, pattern="^set_threads_token$"),
        ],
        states={
            WAIT_OPENAI_KEY:     [MessageHandler(filters.TEXT & ~filters.COMMAND, settings_h.save_openai)],
            WAIT_ELEVENLABS_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, settings_h.save_elevenlabs)],
            WAIT_THREADS_REPLY:  [MessageHandler(filters.TEXT & ~filters.COMMAND, settings_h.save_threads_token)],
        },
        fallbacks=[CommandHandler("cancel", start_h.cancel)],
    )

    app.add_handler(CommandHandler("start",     start_h.start))
    app.add_handler(CommandHandler("help",      start_h.help))
    app.add_handler(CommandHandler("dashboard", start_h.dashboard))
    app.add_handler(CommandHandler("cancel",    start_h.cancel))
    app.add_handler(CommandHandler("admin",     admin_h.panel))

    app.add_handler(youtube_conv)
    app.add_handler(threads_conv)
    app.add_handler(settings_conv)

    app.add_handler(CallbackQueryHandler(start_h.main_menu,       pattern="^main_menu$"))
    app.add_handler(CallbackQueryHandler(youtube_h.menu,          pattern="^yt_menu$"))
    app.add_handler(CallbackQueryHandler(youtube_h.dashboard,     pattern="^yt_dash$"))
    app.add_handler(CallbackQueryHandler(youtube_h.history,       pattern="^yt_history$"))
    app.add_handler(CallbackQueryHandler(youtube_h.select_niche,  pattern="^yt_niche$"))
    app.add_handler(CallbackQueryHandler(youtube_h.set_niche,     pattern="^niche_"))
    app.add_handler(CallbackQueryHandler(threads_h.menu,          pattern="^th_menu$"))
    app.add_handler(CallbackQueryHandler(threads_h.toggle,        pattern="^th_toggle$"))
    app.add_handler(CallbackQueryHandler(threads_h.list_keywords, pattern="^th_keywords$"))
    app.add_handler(CallbackQueryHandler(threads_h.del_keyword,   pattern="^th_del_"))
    app.add_handler(CallbackQueryHandler(threads_h.stats,         pattern="^th_stats$"))
    app.add_handler(CallbackQueryHandler(threads_h.test_reply,    pattern="^th_test$"))
    app.add_handler(CallbackQueryHandler(settings_h.menu,         pattern="^settings$"))
    app.add_handler(CallbackQueryHandler(settings_h.select_voice, pattern="^set_voice$"))
    app.add_handler(CallbackQueryHandler(settings_h.save_voice,   pattern="^voice_"))
    app.add_handler(CallbackQueryHandler(settings_h.select_niche, pattern="^set_niche$"))
    app.add_handler(CallbackQueryHandler(settings_h.select_color, pattern="^set_color$"))
    app.add_handler(CallbackQueryHandler(settings_h.save_color,   pattern="^color_"))
    app.add_handler(CallbackQueryHandler(admin_h.stats,           pattern="^admin_stats$"))

    async def error_handler(update, context):
        logger.error("Exception:", exc_info=context.error)

    app.add_error_handler(error_handler)
    return app


# ── FastAPI + Webhook ────────────────────────────────
ptb_app: Application = None


@asynccontextmanager
async def lifespan(web_app: FastAPI):
    """Запуск / остановка PTB при старте FastAPI"""
    global ptb_app
    ptb_app = build_application()

    webhook_url = os.getenv("WEBHOOK_URL", "").rstrip("/")
    if not webhook_url:
        raise RuntimeError("❌ Задай WEBHOOK_URL в переменных окружения!")

    secret_token = os.getenv("WEBHOOK_SECRET", "mysecret2026")
    full_url     = f"{webhook_url}/webhook"

    await ptb_app.initialize()
    await ptb_app.start()

    # Регистрируем webhook в Telegram
    await ptb_app.bot.set_webhook(
        url=full_url,
        secret_token=secret_token,
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,
    )
    logger.info(f"✅ Webhook установлен: {full_url}")
    logger.info(f"🤖 Бот запущен: @{(await ptb_app.bot.get_me()).username}")

    yield

    # Выключение
    await ptb_app.bot.delete_webhook(drop_pending_updates=True)
    await ptb_app.stop()
    await ptb_app.shutdown()
    logger.info("👋 Бот остановлен")


web_app = FastAPI(title="AI Content Master Bot", lifespan=lifespan)


@web_app.post("/webhook")
async def telegram_webhook(request: Request) -> Response:
    """Принимает обновления от Telegram"""
    # Проверка secret token
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    expected = os.getenv("WEBHOOK_SECRET", "mysecret2026")
    if secret != expected:
        return Response(status_code=403, content="Forbidden")

    data = await request.json()
    update = Update.de_json(data, ptb_app.bot)
    await ptb_app.process_update(update)
    return Response(status_code=200, content="OK")


@web_app.get("/")
async def health():
    """Health check для Koyeb"""
    return {
        "status":  "✅ running",
        "bot":     "AI Content Master Bot",
        "version": "1.0",
    }


@web_app.get("/health")
async def health_check():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    logger.info(f"🌐 Запуск сервера на порту {port}")
    uvicorn.run(
        "bot_webhook:web_app",
        host="0.0.0.0",
        port=port,
        log_level="info",
    )
