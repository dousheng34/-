"""
⚙️ КОНФИГУРАЦИЯ БОТА
Читает из .env файла или переменных окружения
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class Config:
    # ── Telegram ──────────────────────────────────────────
    TELEGRAM_TOKEN: str   = os.getenv("TELEGRAM_TOKEN", "")
    ADMIN_IDS: list       = [
        int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()
    ]

    # ── OpenAI ────────────────────────────────────────────
    OPENAI_API_KEY: str   = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str     = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    # ── ElevenLabs ────────────────────────────────────────
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")

    # ── YouTube ───────────────────────────────────────────
    YOUTUBE_API_KEY: str  = os.getenv("YOUTUBE_API_KEY", "")
    CLIENT_SECRETS: str   = os.getenv("CLIENT_SECRETS_FILE", "client_secret.json")

    # ── Threads ───────────────────────────────────────────
    THREADS_ACCESS_TOKEN: str = os.getenv("THREADS_ACCESS_TOKEN", "")
    THREADS_USER_ID: str      = os.getenv("THREADS_USER_ID", "")
    THREADS_CHECK_INTERVAL: int = int(os.getenv("THREADS_CHECK_INTERVAL", "60"))

    # ── Unsplash / Pexels ─────────────────────────────────
    UNSPLASH_KEY: str     = os.getenv("UNSPLASH_ACCESS_KEY", "")
    PEXELS_KEY: str       = os.getenv("PEXELS_API_KEY", "")

    # ── Настройки по умолчанию ────────────────────────────
    DEFAULT_NICHE: str        = "tech"
    DEFAULT_LANGUAGE: str     = "ru"
    DEFAULT_VOICE: str        = "rachel"
    DEFAULT_COLOR: str        = "dark"
    DEFAULT_RESOLUTION: str   = "1080p"

    # ── Пути ──────────────────────────────────────────────
    OUTPUT_DIR: str       = "output"
    DATA_DIR: str         = "data"
    LOGS_DIR: str         = "logs"

    # ── Лимиты ────────────────────────────────────────────
    MAX_VIDEOS_PER_DAY: int   = 10
    MAX_FREE_VIDEOS: int      = 3       # бесплатных видео без подписки
    DELAY_BETWEEN_SEC: int    = 15

    # ── Монетизация (опционально) ─────────────────────────
    PAYMENT_PROVIDER_TOKEN: str = os.getenv("PAYMENT_PROVIDER_TOKEN", "")
    SUBSCRIPTION_PRICE: int     = 499   # рублей/месяц (для Stars)

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.ADMIN_IDS

    def has_openai(self) -> bool:
        return bool(self.OPENAI_API_KEY)

    def has_elevenlabs(self) -> bool:
        return bool(self.ELEVENLABS_API_KEY)

    def has_threads(self) -> bool:
        return bool(self.THREADS_ACCESS_TOKEN and self.THREADS_USER_ID)
