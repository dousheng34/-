"""
👑 ADMIN HANDLER — панель администратора
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from config import Config
from database.db import Database


class AdminHandler:
    def __init__(self, cfg: Config, db: Database):
        self.cfg = cfg
        self.db  = db

    def _check_admin(self, user_id: int) -> bool:
        return self.cfg.is_admin(user_id)

    async def panel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_id = update.effective_user.id
        if not self._check_admin(user_id):
            await update.message.reply_text("❌ Нет доступа.")
            return

        stats = self.db.get_global_stats()
        text = (
            "👑 <b>ADMIN PANEL</b>\n\n"
            f"👥 Пользователей:  {stats['users']}\n"
            f"⭐ Premium:        {stats['premium']}\n"
            f"🎬 Видео создано:  {stats['videos']}\n"
            f"💬 Threads ответов:{stats['replies']}\n"
        )
        await update.message.reply_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📊 Статистика",    callback_data="admin_stats")],
                [InlineKeyboardButton("📢 Рассылка",     callback_data="admin_broadcast")],
                [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
            ]),
        )

    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer()
        if not self._check_admin(update.effective_user.id):
            return

        stats = self.db.get_global_stats()
        users = self.db.get_all_users()

        text = (
            f"📊 <b>СТАТИСТИКА БОТА</b>\n\n"
            f"👥 Всего пользователей: {stats['users']}\n"
            f"⭐ Premium:             {stats['premium']}\n"
            f"🎬 Видео:               {stats['videos']}\n"
            f"💬 Threads ответов:     {stats['replies']}\n\n"
            f"<b>Последние пользователи:</b>\n"
        )
        for u in users[-10:]:
            pr = "⭐" if u["is_premium"] else "👤"
            text += f"  {pr} @{u['username'] or u['full_name']} ({u['user_id']})\n"

        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]
            ]),
        )

    async def broadcast(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        if not self._check_admin(update.effective_user.id):
            return
        await query.edit_message_text(
            "📢 <b>Рассылка</b>\n\n"
            "Напиши сообщение для рассылки всем пользователям.\n"
            "<i>Используй /broadcast текст</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]
            ]),
        )
