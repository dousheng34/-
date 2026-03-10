"""
📱 THREADS HANDLER — автоответчик для Threads
Использует Meta Threads API + OpenAI GPT для умных ответов
"""

import asyncio
import re
import time
import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from telegram.constants import ParseMode

from config import Config
from database.db import Database

logger = logging.getLogger("ThreadsHandler")

WAIT_THREADS_KEYWORD = 4
WAIT_CUSTOM_REPLY    = 8

REPLY_STYLES = {
    "friendly":      "😊 Дружелюбный",
    "professional":  "👔 Профессиональный",
    "funny":         "😂 Весёлый",
    "short":         "⚡ Краткий",
    "question":      "❓ С вопросом",
}

GPT_STYLE_PROMPTS = {
    "friendly":     "Отвечай тепло, дружелюбно и искренне. Используй эмодзи.",
    "professional": "Отвечай профессионально, вежливо и по делу. Без эмодзи.",
    "funny":        "Отвечай с юмором, остроумно и легко. Уместные эмодзи.",
    "short":        "Отвечай максимально кратко — 1-2 предложения.",
    "question":     "Отвечай с встречным вопросом, чтобы поддержать диалог.",
}


def th_menu_keyboard(is_active: bool = False) -> InlineKeyboardMarkup:
    toggle_label = "🔴 Остановить бота" if is_active else "🟢 Запустить бота"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(toggle_label, callback_data="th_toggle")],
        [
            InlineKeyboardButton("🔑 Ключевые слова", callback_data="th_keywords"),
            InlineKeyboardButton("➕ Добавить слово",  callback_data="th_add_kw"),
        ],
        [
            InlineKeyboardButton("📊 Статистика",   callback_data="th_stats"),
            InlineKeyboardButton("🧪 Тест ответа",  callback_data="th_test"),
        ],
        [InlineKeyboardButton("✏️ Свой промпт",     callback_data="th_custom_reply")],
        [InlineKeyboardButton("🏠 Главное меню",    callback_data="main_menu")],
    ])


class ThreadsHandler:
    def __init__(self, cfg: Config, db: Database):
        self.cfg = cfg
        self.db  = db
        self._active_tasks = {}   # user_id → asyncio.Task

    # ── МЕНЮ ────────────────────────────────────────────────

    async def menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        user_id = update.effective_user.id
        cfg_th  = self.db.get_threads_config(user_id)
        is_active = bool(cfg_th.get("is_active"))
        kw_count  = len(self.db.get_keywords(user_id))
        stats     = self.db.get_threads_stats(user_id)
        has_token = bool(cfg_th.get("access_token"))

        status_line = (
            "🟢 <b>Бот активен</b>" if is_active
            else "🔴 <b>Бот остановлен</b>"
        )
        token_line = (
            "✅ Threads токен подключён"
            if has_token
            else "⚠️ <a href='tg://btn/set_threads_token'>Токен не задан</a>"
        )

        text = (
            f"📱 <b>Threads AutoResponder</b>\n\n"
            f"{status_line}\n"
            f"{token_line}\n\n"
            f"🔑 Ключевых слов: <b>{kw_count}</b>\n"
            f"💬 Ответов всего: <b>{stats['total_replies']}</b>\n"
            f"📅 Сегодня:       <b>{stats['today_replies']}</b>\n\n"
            f"<i>Бот мониторит Threads и автоматически\n"
            f"отвечает на посты с твоими ключевыми словами</i>"
        )
        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=th_menu_keyboard(is_active),
        )

    # ── ВКЛЮЧЕНИЕ / ВЫКЛЮЧЕНИЕ ──────────────────────────────

    async def toggle(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer()
        user_id = update.effective_user.id
        cfg_th  = self.db.get_threads_config(user_id)

        if not cfg_th.get("access_token"):
            await query.edit_message_text(
                "⚠️ <b>Threads токен не настроен!</b>\n\n"
                "Перейди в ⚙️ Настройки → Threads токен\n\n"
                "<b>Как получить токен:</b>\n"
                "1. developers.facebook.com\n"
                "2. Создай приложение → Threads API\n"
                "3. Получи User Access Token\n"
                "4. Скопируй токен сюда",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("⚙️ Настройки", callback_data="settings")],
                    [InlineKeyboardButton("📱 Назад",     callback_data="th_menu")],
                ]),
            )
            return

        new_state = self.db.toggle_threads(user_id)

        if new_state:
            # Запускаем фоновый мониторинг
            if user_id in self._active_tasks:
                self._active_tasks[user_id].cancel()
            task = asyncio.create_task(
                self._monitor_threads(context, user_id)
            )
            self._active_tasks[user_id] = task
            text = (
                "🟢 <b>Threads AutoResponder запущен!</b>\n\n"
                "Бот мониторит твои упоминания каждую минуту\n"
                "и автоматически отвечает на ключевые слова.\n\n"
                "⚠️ Убедись что бот не закрыт."
            )
        else:
            # Останавливаем задачу
            if user_id in self._active_tasks:
                self._active_tasks[user_id].cancel()
                del self._active_tasks[user_id]
            text = "🔴 <b>Threads AutoResponder остановлен</b>"

        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📱 Меню Threads", callback_data="th_menu")],
                [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
            ]),
        )

    # ── МОНИТОРИНГ THREADS ───────────────────────────────────

    async def _monitor_threads(self, context, user_id: int):
        """Фоновая задача мониторинга Threads"""
        logger.info(f"Threads monitor started for user {user_id}")
        replied_ids = set()

        while True:
            try:
                cfg_th = self.db.get_threads_config(user_id)
                if not cfg_th.get("is_active"):
                    break

                token   = cfg_th.get("access_token", "")
                ig_uid  = cfg_th.get("ig_user_id", "")
                keywords = self.db.get_keywords(user_id)

                if token and ig_uid:
                    # Получаем упоминания через Threads API
                    mentions = await self._fetch_threads_mentions(token, ig_uid)

                    for post in mentions:
                        post_id   = post.get("id", "")
                        post_text = post.get("text", "")

                        if post_id in replied_ids:
                            continue

                        # Проверяем ключевые слова
                        matched_kw = None
                        custom_reply = ""

                        for kw_row in keywords:
                            kw = kw_row["keyword"].lower()
                            if kw in post_text.lower():
                                matched_kw   = kw
                                custom_reply = kw_row.get("reply_text", "")
                                break

                        if matched_kw:
                            # Генерируем ответ
                            reply = await self._generate_reply(
                                post_text   = post_text,
                                user_id     = user_id,
                                cfg_th      = cfg_th,
                                custom_reply= custom_reply,
                            )

                            # Задержка перед ответом
                            delay = cfg_th.get("reply_delay", 5)
                            await asyncio.sleep(delay)

                            # Отправляем ответ в Threads
                            sent = await self._post_threads_reply(
                                token=token, ig_uid=ig_uid,
                                post_id=post_id, reply_text=reply,
                            )

                            if sent:
                                replied_ids.add(post_id)
                                self.db.log_threads_reply(
                                    user_id=user_id,
                                    thread_id=post_id,
                                    post_text=post_text[:200],
                                    reply_sent=reply,
                                    keyword=matched_kw,
                                )

                                # Уведомляем пользователя в Telegram
                                await context.bot.send_message(
                                    chat_id=user_id,
                                    text=(
                                        f"📱 <b>Threads: Новый ответ!</b>\n\n"
                                        f"🔑 Ключ: <code>{matched_kw}</code>\n"
                                        f"📝 Пост: {post_text[:100]}…\n\n"
                                        f"💬 Ответил:\n<i>{reply}</i>"
                                    ),
                                    parse_mode=ParseMode.HTML,
                                )
                                logger.info(f"Replied to {post_id} kw={matched_kw}")

            except asyncio.CancelledError:
                logger.info(f"Monitor stopped for {user_id}")
                break
            except Exception as e:
                logger.error(f"Monitor error: {e}")

            # Ждём перед следующей проверкой
            await asyncio.sleep(self.cfg.THREADS_CHECK_INTERVAL)

    async def _fetch_threads_mentions(self, token: str, ig_uid: str) -> list:
        """Получает список постов/упоминаний через Threads API"""
        import aiohttp
        try:
            url = f"https://graph.threads.net/v1.0/{ig_uid}/threads"
            params = {
                "fields": "id,text,timestamp,username",
                "access_token": token,
                "limit": 20,
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=15)) as r:
                    if r.status == 200:
                        data = await r.json()
                        return data.get("data", [])
                    else:
                        body = await r.text()
                        logger.warning(f"Threads API {r.status}: {body[:200]}")
        except Exception as e:
            logger.warning(f"_fetch_threads_mentions: {e}")
        return []

    async def _post_threads_reply(self, token: str, ig_uid: str,
                                   post_id: str, reply_text: str) -> bool:
        """Отправляет ответ в Threads через API"""
        import aiohttp
        try:
            # Шаг 1: Создаём media container
            create_url = f"https://graph.threads.net/v1.0/{ig_uid}/threads"
            create_data = {
                "media_type": "TEXT",
                "text": reply_text,
                "reply_to_id": post_id,
                "access_token": token,
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(create_url, data=create_data,
                                        timeout=aiohttp.ClientTimeout(total=15)) as r:
                    if r.status != 200:
                        return False
                    container_id = (await r.json()).get("id")

                if not container_id:
                    return False

                # Ждём обработки
                await asyncio.sleep(3)

                # Шаг 2: Публикуем
                pub_url = f"https://graph.threads.net/v1.0/{ig_uid}/threads_publish"
                pub_data = {
                    "creation_id": container_id,
                    "access_token": token,
                }
                async with session.post(pub_url, data=pub_data,
                                        timeout=aiohttp.ClientTimeout(total=15)) as r:
                    return r.status == 200

        except Exception as e:
            logger.error(f"_post_threads_reply: {e}")
            return False

    async def _generate_reply(self, post_text: str, user_id: int,
                               cfg_th: dict, custom_reply: str = "") -> str:
        """Генерирует ответ через GPT или использует шаблон"""
        if custom_reply:
            return custom_reply

        style   = cfg_th.get("reply_style", "friendly")
        custom_prompt = cfg_th.get("custom_prompt", "")
        style_hint = GPT_STYLE_PROMPTS.get(style, GPT_STYLE_PROMPTS["friendly"])

        settings = self.db.get_user_settings(user_id)
        api_key  = settings.get("openai_api_key", self.cfg.OPENAI_API_KEY)

        if api_key:
            try:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=api_key)

                system = (
                    f"Ты помощник который отвечает на посты в Threads (социальная сеть).\n"
                    f"Стиль: {style_hint}\n"
                    f"{'Дополнительно: ' + custom_prompt if custom_prompt else ''}\n"
                    f"Пиши на том же языке что и пост. Максимум 200 символов."
                )
                resp = await client.chat.completions.create(
                    model=self.cfg.OPENAI_MODEL,
                    messages=[
                        {"role": "system", "content": system},
                        {"role": "user",   "content": f"Пост:\n{post_text}\n\nНапиши ответ:"},
                    ],
                    max_tokens=150,
                    temperature=0.8,
                )
                return resp.choices[0].message.content.strip()
            except Exception as e:
                logger.warning(f"GPT reply error: {e}")

        # Fallback шаблоны
        templates = {
            "friendly":     "Спасибо за пост! 😊 Очень интересно!",
            "professional": "Благодарю за публикацию. Ценная информация.",
            "funny":        "Хахаха, это огонь! 🔥",
            "short":        "👍 Согласен!",
            "question":     "Интересно! А что думаешь насчёт этого? 🤔",
        }
        return templates.get(style, "Спасибо! 👍")

    # ── КЛЮЧЕВЫЕ СЛОВА ───────────────────────────────────────

    async def add_keyword(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            "🔑 <b>Добавить ключевое слово</b>\n\n"
            "Напиши ключевое слово (или фразу):\n\n"
            "<i>Бот будет отвечать на все посты в Threads,\n"
            "содержащие это слово</i>\n\n"
            "Примеры:\n"
            "• <code>ChatGPT</code>\n"
            "• <code>нейросети</code>\n"
            "• <code>заработок</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Отмена", callback_data="th_menu")]
            ]),
        )
        return WAIT_THREADS_KEYWORD

    async def receive_keyword(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        keyword = update.message.text.strip()
        user_id = update.effective_user.id

        kw_id = self.db.add_keyword(user_id, keyword)
        keywords = self.db.get_keywords(user_id)

        await update.message.reply_text(
            f"✅ <b>Ключевое слово добавлено!</b>\n\n"
            f"🔑 <code>{keyword}</code>\n\n"
            f"Всего ключевых слов: <b>{len(keywords)}</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("➕ Ещё слово",    callback_data="th_add_kw")],
                [InlineKeyboardButton("📋 Список слов", callback_data="th_keywords")],
                [InlineKeyboardButton("📱 Меню",        callback_data="th_menu")],
            ]),
        )
        return ConversationHandler.END

    async def list_keywords(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        user_id  = update.effective_user.id
        keywords = self.db.get_keywords(user_id)

        if not keywords:
            await query.edit_message_text(
                "🔑 <b>Ключевых слов нет</b>\n\nДобавь первое!",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("➕ Добавить", callback_data="th_add_kw")],
                    [InlineKeyboardButton("📱 Назад",   callback_data="th_menu")],
                ]),
            )
            return

        text = "🔑 <b>Ключевые слова:</b>\n\n"
        buttons = []
        for kw in keywords:
            text += f"• <code>{kw['keyword']}</code> — {kw['hits']} срабатываний\n"
            buttons.append([
                InlineKeyboardButton(
                    f"🗑 {kw['keyword'][:20]}",
                    callback_data=f"th_del_{kw['id']}"
                )
            ])

        buttons.append([
            InlineKeyboardButton("➕ Добавить", callback_data="th_add_kw"),
            InlineKeyboardButton("📱 Назад",   callback_data="th_menu"),
        ])

        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    async def del_keyword(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer()
        kw_id   = int(query.data.replace("th_del_", ""))
        user_id = update.effective_user.id
        self.db.delete_keyword(kw_id, user_id)
        await query.answer("✅ Удалено!", show_alert=True)
        await self.list_keywords(update, context)

    # ── СВОЙ ПРОМПТ ─────────────────────────────────────────

    async def set_custom_reply(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        cfg_th = self.db.get_threads_config(update.effective_user.id)
        current = cfg_th.get("custom_prompt", "Нет")

        await query.edit_message_text(
            f"✏️ <b>Свой промпт для ответов</b>\n\n"
            f"Текущий: <i>{current[:100]}</i>\n\n"
            f"Напиши инструкцию для AI как отвечать:\n\n"
            f"<i>Например: Всегда упоминай наш канал @myChannel\n"
            f"и предлагай перейти по ссылке</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Отмена", callback_data="th_menu")]
            ]),
        )
        return WAIT_CUSTOM_REPLY

    async def receive_custom_reply(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        prompt  = update.message.text.strip()
        user_id = update.effective_user.id
        self.db.save_threads_config(user_id, custom_prompt=prompt)
        await update.message.reply_text(
            f"✅ <b>Промпт сохранён!</b>\n\n<i>{prompt[:200]}</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📱 Меню Threads", callback_data="th_menu")]
            ]),
        )
        return ConversationHandler.END

    # ── СТАТИСТИКА ───────────────────────────────────────────

    async def stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer()
        user_id = update.effective_user.id
        stats   = self.db.get_threads_stats(user_id)
        keywords= self.db.get_keywords(user_id)

        top_kw = sorted(keywords, key=lambda x: x["hits"], reverse=True)[:5]
        top_text = "\n".join(
            f"  • <code>{k['keyword']}</code>: {k['hits']} раз"
            for k in top_kw
        ) or "  Нет данных"

        text = (
            f"📊 <b>Threads Статистика</b>\n\n"
            f"💬 Всего ответов:  {stats['total_replies']}\n"
            f"📅 Сегодня:        {stats['today_replies']}\n"
            f"🔑 Ключевых слов:  {len(keywords)}\n\n"
            f"<b>Топ ключевые слова:</b>\n{top_text}"
        )
        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📱 Назад", callback_data="th_menu")]
            ]),
        )

    # ── ТЕСТ ОТВЕТА ─────────────────────────────────────────

    async def test_reply(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query   = update.callback_query
        await query.answer("⏳ Тестируем...")
        user_id = update.effective_user.id
        cfg_th  = self.db.get_threads_config(user_id)

        test_post = "Привет! Расскажи про нейросети и ChatGPT — это реально работает?"
        reply = await self._generate_reply(
            post_text=test_post,
            user_id=user_id,
            cfg_th=cfg_th,
        )

        await query.edit_message_text(
            f"🧪 <b>Тест автоответа</b>\n\n"
            f"📝 <b>Тестовый пост:</b>\n"
            f"<i>{test_post}</i>\n\n"
            f"💬 <b>Сгенерированный ответ:</b>\n"
            f"<i>{reply}</i>\n\n"
            f"Стиль: <b>{REPLY_STYLES.get(cfg_th.get('reply_style','friendly'))}</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📱 Меню Threads", callback_data="th_menu")]
            ]),
        )
