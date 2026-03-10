"""
⚙️ SETTINGS HANDLER — настройки пользователя
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from telegram.constants import ParseMode

from config import Config
from database.db import Database

WAIT_OPENAI_KEY     = 3
WAIT_ELEVENLABS_KEY = 4
WAIT_THREADS_REPLY  = 5

VOICES = {
    "rachel": "👩 Rachel (спокойный)",
    "adam":   "👨 Adam (нейтральный)",
    "bella":  "👱‍♀️ Bella (мягкий)",
    "domi":   "💪 Domi (сильный)",
    "josh":   "🎙️ Josh (глубокий)",
    "sam":    "🎤 Sam (хриплый)",
}

COLORS = {
    "dark":   "🌑 Тёмная",
    "light":  "☀️ Светлая",
    "red":    "🔴 Красная",
    "gold":   "🟡 Золотая",
    "blue":   "🔵 Синяя",
    "purple": "🟣 Фиолетовая",
    "green":  "🟢 Зелёная",
}

NICHES = {
    "tech":       "💻 Технологии",
    "finance":    "💰 Финансы",
    "gaming":     "🎮 Гейминг",
    "horror":     "👻 Хоррор",
    "motivation": "🔥 Мотивация",
    "health":     "💪 Здоровье",
    "history":    "📜 История",
    "news":       "📰 Новости",
    "business":   "📈 Бизнес",
    "education":  "📚 Образование",
}


def settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔑 OpenAI API Key",      callback_data="set_openai")],
        [InlineKeyboardButton("🎙️ ElevenLabs API Key",  callback_data="set_elevenlabs")],
        [InlineKeyboardButton("📱 Threads Token",       callback_data="set_threads_token")],
        [InlineKeyboardButton("🎵 Голос",               callback_data="set_voice"),
         InlineKeyboardButton("🎨 Цвет",                callback_data="set_color")],
        [InlineKeyboardButton("🎯 Ниша",                callback_data="set_niche")],
        [InlineKeyboardButton("🏠 Главное меню",        callback_data="main_menu")],
    ])


class SettingsHandler:
    def __init__(self, cfg: Config, db: Database):
        self.cfg = cfg
        self.db  = db

    # ── ГЛАВНОЕ МЕНЮ НАСТРОЕК ────────────────────────────────

    async def menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer()
        user_id  = update.effective_user.id
        settings = self.db.get_user_settings(user_id)
        cfg_th   = self.db.get_threads_config(user_id)

        openai_ok   = "✅" if settings.get("openai_api_key") or self.cfg.OPENAI_API_KEY    else "❌"
        el_ok       = "✅" if settings.get("elevenlabs_api_key") or self.cfg.ELEVENLABS_API_KEY else "❌"
        threads_ok  = "✅" if cfg_th.get("access_token")                                    else "❌"
        voice       = settings.get("voice_name",    self.cfg.DEFAULT_VOICE)
        color       = settings.get("color_scheme",  self.cfg.DEFAULT_COLOR)
        niche       = settings.get("niche",         self.cfg.DEFAULT_NICHE)

        text = (
            "⚙️ <b>НАСТРОЙКИ</b>\n\n"
            f"{openai_ok} OpenAI API Key\n"
            f"{el_ok} ElevenLabs API Key\n"
            f"{threads_ok} Threads Token\n\n"
            f"🎵 Голос:   <b>{VOICES.get(voice, voice)}</b>\n"
            f"🎨 Цвет:    <b>{COLORS.get(color, color)}</b>\n"
            f"🎯 Ниша:    <b>{NICHES.get(niche, niche)}</b>\n\n"
            "<i>Нажми для изменения:</i>"
        )
        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=settings_keyboard(),
        )

    # ── OPENAI ───────────────────────────────────────────────

    async def ask_openai(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            "🔑 <b>OpenAI API Key</b>\n\n"
            "Отправь свой API ключ:\n"
            "<code>sk-proj-xxxxxxxxxxxx</code>\n\n"
            "📋 Где взять:\n"
            "platform.openai.com → API Keys\n\n"
            "<i>⚠️ Ключ хранится только в базе данных бота</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Отмена", callback_data="settings")]
            ]),
        )
        return WAIT_OPENAI_KEY

    async def save_openai(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        key     = update.message.text.strip()
        user_id = update.effective_user.id

        # Удаляем сообщение с ключом для безопасности
        try:
            await update.message.delete()
        except Exception:
            pass

        if not key.startswith("sk-"):
            await update.message.reply_text(
                "❌ Неверный формат ключа. Должен начинаться с <code>sk-</code>",
                parse_mode=ParseMode.HTML,
            )
            return WAIT_OPENAI_KEY

        self.db.update_setting(user_id, "openai_api_key", key)
        await context.bot.send_message(
            chat_id=user_id,
            text="✅ <b>OpenAI API Key сохранён!</b>\n\n🔐 Ключ надёжно сохранён в базе данных.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
            ]),
        )
        return ConversationHandler.END

    # ── ELEVENLABS ───────────────────────────────────────────

    async def ask_elevenlabs(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            "🎙️ <b>ElevenLabs API Key</b>\n\n"
            "Отправь свой API ключ ElevenLabs:\n\n"
            "📋 Где взять:\n"
            "elevenlabs.io → Profile → API Key\n\n"
            "🆓 Free tier: 10,000 символов/месяц\n"
            "💰 Starter: $5/мес — 30,000 символов\n\n"
            "<i>Без ключа используется Google TTS (бесплатно)</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Отмена", callback_data="settings")]
            ]),
        )
        return WAIT_ELEVENLABS_KEY

    async def save_elevenlabs(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        key     = update.message.text.strip()
        user_id = update.effective_user.id
        try:
            await update.message.delete()
        except Exception:
            pass
        self.db.update_setting(user_id, "elevenlabs_api_key", key)
        await context.bot.send_message(
            chat_id=user_id,
            text="✅ <b>ElevenLabs API Key сохранён!</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
            ]),
        )
        return ConversationHandler.END

    # ── THREADS TOKEN ────────────────────────────────────────

    async def ask_threads_token(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            "📱 <b>Threads Access Token</b>\n\n"
            "Отправь токен доступа Threads API\n\n"
            "<b>Как получить:</b>\n"
            "1️⃣ developers.facebook.com\n"
            "2️⃣ Мои приложения → Создать приложение\n"
            "3️⃣ Тип: Business → Далее\n"
            "4️⃣ Добавить продукт: Threads API\n"
            "5️⃣ Инструменты → Graph API Explorer\n"
            "6️⃣ Сгенерировать User Access Token\n"
            "7️⃣ Скопируй токен и отправь сюда\n\n"
            "<i>Также нужен Threads User ID</i>\n"
            "<i>Формат: EAABxxxx...</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Отмена", callback_data="settings")]
            ]),
        )
        return WAIT_THREADS_REPLY

    async def save_threads_token(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        text    = update.message.text.strip()
        user_id = update.effective_user.id
        try:
            await update.message.delete()
        except Exception:
            pass

        # Формат: TOKEN USER_ID (через пробел)
        parts = text.split()
        if len(parts) >= 2:
            token  = parts[0]
            uid    = parts[1]
        else:
            token  = text
            uid    = ""

        self.db.save_threads_config(
            user_id,
            access_token=token,
            ig_user_id=uid,
        )
        await context.bot.send_message(
            chat_id=user_id,
            text=(
                "✅ <b>Threads токен сохранён!</b>\n\n"
                f"🔑 Токен: <code>{'*' * 10}...{token[-6:]}</code>\n"
                f"👤 User ID: <code>{uid or 'не указан'}</code>\n\n"
                "<i>Теперь можно запустить AutoResponder!</i>"
            ),
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📱 Threads меню", callback_data="th_menu")],
                [InlineKeyboardButton("⚙️ Настройки",   callback_data="settings")],
            ]),
        )
        return ConversationHandler.END

    # ── ГОЛОС ────────────────────────────────────────────────

    async def select_voice(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        buttons = []
        items = list(VOICES.items())
        for i in range(0, len(items), 2):
            row = []
            for key, label in items[i:i+2]:
                row.append(InlineKeyboardButton(label, callback_data=f"voice_{key}"))
            buttons.append(row)
        buttons.append([InlineKeyboardButton("🏠 Назад", callback_data="settings")])
        await query.edit_message_text(
            "🎵 <b>Выбери голос ElevenLabs:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    async def save_voice(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer()
        voice   = query.data.replace("voice_", "")
        user_id = update.effective_user.id
        self.db.update_setting(user_id, "voice_name", voice)
        label = VOICES.get(voice, voice)
        await query.edit_message_text(
            f"✅ <b>Голос установлен:</b> {label}",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
            ]),
        )

    # ── ЦВЕТ ─────────────────────────────────────────────────

    async def select_color(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        buttons = []
        items = list(COLORS.items())
        for i in range(0, len(items), 2):
            row = []
            for key, label in items[i:i+2]:
                row.append(InlineKeyboardButton(label, callback_data=f"color_{key}"))
            buttons.append(row)
        buttons.append([InlineKeyboardButton("🏠 Назад", callback_data="settings")])
        await query.edit_message_text(
            "🎨 <b>Выбери цветовую схему видео:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    async def save_color(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer()
        color   = query.data.replace("color_", "")
        user_id = update.effective_user.id
        self.db.update_setting(user_id, "color_scheme", color)
        label = COLORS.get(color, color)
        await query.edit_message_text(
            f"✅ <b>Цвет установлен:</b> {label}",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")]
            ]),
        )

    # ── НИША ─────────────────────────────────────────────────

    async def select_niche(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        buttons = []
        items = list(NICHES.items())
        for i in range(0, len(items), 2):
            row = []
            for key, label in items[i:i+2]:
                row.append(InlineKeyboardButton(label, callback_data=f"niche_{key}"))
            buttons.append(row)
        buttons.append([InlineKeyboardButton("🏠 Назад", callback_data="settings")])
        await query.edit_message_text(
            "🎯 <b>Выбери нишу канала:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(buttons),
        )
