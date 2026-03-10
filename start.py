"""
🏠 START HANDLER — главное меню бота
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
from config import Config
from database.db import Database


MAIN_MENU_TEXT = """
🤖 <b>AI CONTENT MASTER BOT</b>

Твой личный помощник для:
📹 Авто-создания YouTube видео
📱 Авто-ответов в Threads
📊 Аналитики и статистики

Выбери раздел 👇
"""

HELP_TEXT = """
📖 <b>ПОМОЩЬ</b>

<b>Команды:</b>
/start — главное меню
/dashboard — статистика
/cancel — отмена действия
/help — эта справка

<b>Разделы:</b>

🎬 <b>YouTube Automation</b>
• Авто-поиск трендовых тем
• GPT-4o пишет сценарий
• ElevenLabs синтез голоса
• Авто-сборка видео
• Загрузка на YouTube

📱 <b>Threads AutoResponder</b>
• Мониторинг упоминаний
• Авто-ответы через AI
• Ключевые слова
• Статистика ответов

⚙️ <b>Настройки</b>
• API ключи
• Голос, ниша, стиль
• Уведомления

<i>Вопросы? @support</i>
"""


def main_keyboard(is_premium: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("🎬 YouTube Automation", callback_data="yt_menu")],
        [InlineKeyboardButton("📱 Threads AutoResponder", callback_data="th_menu")],
        [
            InlineKeyboardButton("📊 Статистика", callback_data="yt_dash"),
            InlineKeyboardButton("⚙️ Настройки", callback_data="settings"),
        ],
    ]
    if not is_premium:
        rows.append([InlineKeyboardButton("⭐ Premium доступ", callback_data="get_premium")])
    return InlineKeyboardMarkup(rows)


class StartHandler:
    def __init__(self, cfg: Config, db: Database):
        self.cfg = cfg
        self.db  = db

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        self.db.upsert_user(user.id, user.username or "", user.full_name or "")
        premium = self.db.is_premium(user.id)

        await update.message.reply_text(
            MAIN_MENU_TEXT,
            parse_mode=ParseMode.HTML,
            reply_markup=main_keyboard(premium),
        )

    async def main_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        user = update.effective_user
        premium = self.db.is_premium(user.id)

        await query.edit_message_text(
            MAIN_MENU_TEXT,
            parse_mode=ParseMode.HTML,
            reply_markup=main_keyboard(premium),
        )

    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            HELP_TEXT,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
            ]),
        )

    async def dashboard(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        jobs    = self.db.get_user_jobs(user_id, limit=5)
        stats   = self.db.get_yt_stats()
        th_st   = self.db.get_threads_stats(user_id)
        premium = self.db.is_premium(user_id)

        uploaded = sum(1 for j in jobs if j["status"] == "uploaded")
        done     = sum(1 for j in jobs if j["status"] == "assembled")

        text = (
            f"📊 <b>ТВОЯ СТАТИСТИКА</b>\n\n"
            f"{'⭐ Premium' if premium else '🆓 Free'}\n\n"
            f"<b>🎬 YouTube:</b>\n"
            f"  Всего видео: {len(jobs)}\n"
            f"  Загружено:   {uploaded}\n"
            f"  Готово:      {done}\n\n"
            f"<b>📱 Threads:</b>\n"
            f"  Всего ответов: {th_st['total_replies']}\n"
            f"  Сегодня:       {th_st['today_replies']}\n\n"
        )

        if jobs:
            text += "<b>🕐 Последние видео:</b>\n"
            for j in jobs[:5]:
                st_icon = {"uploaded": "✅", "assembled": "🎬", "failed": "❌"}.get(j["status"], "⏳")
                topic_short = j["topic"][:35] + "…" if len(j["topic"]) > 35 else j["topic"]
                text += f"  {st_icon} {topic_short}\n"

        await update.message.reply_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🎬 YouTube меню", callback_data="yt_menu")],
                [InlineKeyboardButton("📱 Threads меню", callback_data="th_menu")],
                [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
            ]),
        )

    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data.clear()
        await update.message.reply_text(
            "❌ Действие отменено.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")]
            ]),
        )
        from telegram.ext import ConversationHandler
        return ConversationHandler.END
