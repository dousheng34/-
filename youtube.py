"""
🎬 YOUTUBE HANDLER — всё для YouTube Automation
"""

import uuid
import asyncio
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from telegram.constants import ParseMode

from config import Config
from database.db import Database

# Состояния
WAIT_TOPIC = 0
WAIT_COUNT = 2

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

def yt_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Авто (из трендов)", callback_data="yt_run")],
        [InlineKeyboardButton("✏️ Своя тема",         callback_data="yt_topic")],
        [InlineKeyboardButton("🎯 Выбрать нишу",       callback_data="yt_niche")],
        [InlineKeyboardButton("📊 История задач",      callback_data="yt_history")],
        [InlineKeyboardButton("📈 Статистика",         callback_data="yt_dash")],
        [InlineKeyboardButton("🏠 Назад",              callback_data="main_menu")],
    ])

def count_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("1 видео",  callback_data="yt_count_1"),
            InlineKeyboardButton("3 видео",  callback_data="yt_count_3"),
            InlineKeyboardButton("5 видео",  callback_data="yt_count_5"),
        ],
        [InlineKeyboardButton("🏠 Отмена", callback_data="yt_menu")],
    ])

def niche_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    items = list(NICHES.items())
    for i in range(0, len(items), 2):
        row = []
        for key, label in items[i:i+2]:
            row.append(InlineKeyboardButton(label, callback_data=f"niche_{key}"))
        buttons.append(row)
    buttons.append([InlineKeyboardButton("🏠 Назад", callback_data="yt_menu")])
    return InlineKeyboardMarkup(buttons)


class YouTubeHandler:
    def __init__(self, cfg: Config, db: Database):
        self.cfg = cfg
        self.db  = db

    async def menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        user_id  = update.effective_user.id
        settings = self.db.get_user_settings(user_id)
        niche    = settings.get("niche", self.cfg.DEFAULT_NICHE)
        niche_lbl = NICHES.get(niche, niche)

        text = (
            "🎬 <b>YouTube Automation</b>\n\n"
            f"📌 Текущая ниша: <b>{niche_lbl}</b>\n\n"
            "Выбери действие:"
        )
        await query.edit_message_text(text, parse_mode=ParseMode.HTML,
                                      reply_markup=yt_menu_keyboard())

    # ── АВТО ЗАПУСК ─────────────────────────────────────────

    async def start_pipeline(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            "🚀 <b>Авто-режим</b>\n\nСколько видео создать?",
            parse_mode=ParseMode.HTML,
            reply_markup=count_keyboard(),
        )
        return WAIT_COUNT

    async def receive_count(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        count = int(query.data.split("_")[-1])
        user_id = update.effective_user.id

        # Проверка лимитов
        if not self.db.is_premium(user_id):
            today_count = self.db.count_user_jobs_today(user_id)
            if today_count >= self.cfg.MAX_FREE_VIDEOS:
                await query.edit_message_text(
                    f"⚠️ <b>Дневной лимит исчерпан</b>\n\n"
                    f"Бесплатный план: {self.cfg.MAX_FREE_VIDEOS} видео/день\n\n"
                    f"Получи Premium для безлимитного доступа!",
                    parse_mode=ParseMode.HTML,
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("⭐ Получить Premium", callback_data="get_premium")],
                        [InlineKeyboardButton("🏠 Главное меню",     callback_data="main_menu")],
                    ]),
                )
                return ConversationHandler.END

        settings = self.db.get_user_settings(user_id)
        niche    = settings.get("niche", self.cfg.DEFAULT_NICHE)
        context.user_data["count"] = count
        context.user_data["niche"] = niche

        msg = await query.edit_message_text(
            f"⏳ <b>Запускаю pipeline...</b>\n\n"
            f"📌 Ниша: <b>{NICHES.get(niche, niche)}</b>\n"
            f"📹 Видео: <b>{count}</b>\n\n"
            f"🔍 Шаг 1/5: Ищем тренды...",
            parse_mode=ParseMode.HTML,
        )

        asyncio.create_task(
            self._run_pipeline_task(
                update=update,
                context=context,
                message=msg,
                count=count,
                niche=niche,
                topic=None,
                user_id=user_id,
            )
        )
        return ConversationHandler.END

    # ── СВОЯ ТЕМА ───────────────────────────────────────────

    async def custom_topic(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            "✏️ <b>Своя тема</b>\n\n"
            "Напиши тему для видео:\n\n"
            "<i>Например: Топ 10 способов заработка в 2026</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ Отмена", callback_data="yt_menu")]
            ]),
        )
        return WAIT_TOPIC

    async def receive_topic(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        topic   = update.message.text.strip()
        user_id = update.effective_user.id
        settings = self.db.get_user_settings(user_id)
        niche   = settings.get("niche", self.cfg.DEFAULT_NICHE)

        msg = await update.message.reply_text(
            f"✅ <b>Тема принята:</b> {topic}\n\n"
            f"⏳ Запускаю pipeline...\n"
            f"🔍 Шаг 1/5: Подготовка...",
            parse_mode=ParseMode.HTML,
        )

        asyncio.create_task(
            self._run_pipeline_task(
                update=update,
                context=context,
                message=msg,
                count=1,
                niche=niche,
                topic=topic,
                user_id=user_id,
            )
        )
        return ConversationHandler.END

    # ── PIPELINE TASK ────────────────────────────────────────

    async def _run_pipeline_task(
        self, update, context, message, count, niche, topic, user_id
    ):
        """Асинхронный pipeline — запускается в фоне"""
        import sys, os
        sys.path.insert(0, str(Path(__file__).parent.parent.parent / "AI_YouTube_Automation"))

        settings = self.db.get_user_settings(user_id)

        results = []
        for i in range(count):
            job_id = uuid.uuid4().hex[:8]
            topic_text = topic or f"Авто тема #{i+1}"

            try:
                # Обновляем статус
                await message.edit_text(
                    f"⏳ <b>Видео {i+1}/{count}</b>\n\n"
                    f"🔍 Ищем тренды...",
                    parse_mode=ParseMode.HTML,
                )
                await asyncio.sleep(0.5)

                # ── Тренды ──
                try:
                    from modules.trend_hunter import TrendHunter
                    hunter = TrendHunter(niche=niche)
                    if not topic:
                        topics = hunter.find_best_topics(count=1)
                        topic_text = topics[0]["title"] if topics else f"Топ 10 фактов {niche} 2026"
                        keywords   = topics[0].get("keywords", []) if topics else []
                    else:
                        keywords = [topic]
                except Exception:
                    keywords = [topic_text]

                self.db.add_job(job_id, user_id, topic_text, niche)

                # ── Сценарий ──
                await message.edit_text(
                    f"⏳ <b>Видео {i+1}/{count}</b>\n\n"
                    f"✅ Тема: {topic_text[:40]}\n"
                    f"✍️ Пишем сценарий...",
                    parse_mode=ParseMode.HTML,
                )

                openai_key = settings.get("openai_api_key", self.cfg.OPENAI_API_KEY)
                from modules.script_writer import ScriptWriter
                writer = ScriptWriter(api_key=openai_key)
                script = writer.write_script(
                    topic=topic_text, niche=niche,
                    language=settings.get("language", "ru"),
                    keywords=keywords,
                )

                # Сохраняем сценарий
                script_dir = Path("output/scripts")
                script_dir.mkdir(parents=True, exist_ok=True)
                script_path = str(script_dir / f"{job_id}.json")
                writer.save_script(script, str(script_dir))

                self.db.update_job(job_id, status="scripted", script_path=script_path)

                # ── Голос ──
                await message.edit_text(
                    f"⏳ <b>Видео {i+1}/{count}</b>\n\n"
                    f"✅ Тема: {topic_text[:40]}\n"
                    f"✅ Сценарий: ~{script.estimated_duration_sec//60} мин\n"
                    f"🎙️ Синтез голоса...",
                    parse_mode=ParseMode.HTML,
                )

                el_key  = settings.get("elevenlabs_api_key", self.cfg.ELEVENLABS_API_KEY)
                voice   = settings.get("voice_name", self.cfg.DEFAULT_VOICE)
                audio_dir = Path("output/audio")
                audio_dir.mkdir(parents=True, exist_ok=True)
                audio_path = str(audio_dir / f"{job_id}.mp3")

                from modules.voice_artist import VoiceArtist
                va = VoiceArtist(elevenlabs_api_key=el_key, voice_name=voice)
                voice_ok = va.create_voice(
                    text=script.full_text,
                    output_path=audio_path,
                    language=settings.get("language", "ru"),
                )

                if voice_ok:
                    self.db.update_job(job_id, status="voiced", audio_path=audio_path)

                # ── Thumbnail ──
                await message.edit_text(
                    f"⏳ <b>Видео {i+1}/{count}</b>\n\n"
                    f"✅ Тема: {topic_text[:40]}\n"
                    f"✅ Сценарий готов\n"
                    f"✅ {'Голос готов' if voice_ok else 'Голос (демо)'}\n"
                    f"🖼️ Создаём превью...",
                    parse_mode=ParseMode.HTML,
                )

                color  = settings.get("color_scheme", self.cfg.DEFAULT_COLOR)
                thumb_dir = Path("output/thumbnails")
                thumb_dir.mkdir(parents=True, exist_ok=True)
                thumb_path = str(thumb_dir / f"{job_id}.jpg")

                from modules.video_assembler import VideoAssembler
                assembler = VideoAssembler(
                    color_scheme=color,
                    unsplash_key=settings.get("unsplash_key", self.cfg.UNSPLASH_KEY),
                )
                assembler.create_thumbnail(
                    title=topic_text,
                    output_path=thumb_path,
                    color_scheme=color,
                )

                # ── Сборка видео ──
                await message.edit_text(
                    f"⏳ <b>Видео {i+1}/{count}</b>\n\n"
                    f"✅ Тема готова\n"
                    f"✅ Сценарий готов\n"
                    f"✅ Голос {'готов' if voice_ok else '(демо)'}\n"
                    f"✅ Превью создано\n"
                    f"🎬 Собираем видео... (2-5 мин)",
                    parse_mode=ParseMode.HTML,
                )

                video_ok = False
                video_path = ""
                if voice_ok and Path(audio_path).exists() and Path(audio_path).stat().st_size > 100:
                    video_dir = Path("output/videos")
                    video_dir.mkdir(parents=True, exist_ok=True)
                    video_path = str(video_dir / f"{job_id}.mp4")
                    video_ok = assembler.assemble_video(
                        audio_path=audio_path,
                        output_path=video_path,
                        sections=script.sections,
                        title=topic_text,
                        color_scheme=color,
                    )

                status = "assembled" if (video_ok or thumb_path) else "scripted"
                self.db.update_job(
                    job_id, status=status,
                    video_path=video_path if video_ok else "",
                    thumb_path=thumb_path,
                    finished_at=__import__("datetime").datetime.now().isoformat(),
                )

                results.append({
                    "job_id": job_id, "topic": topic_text,
                    "status": status, "thumb": thumb_path,
                    "video": video_path if video_ok else None,
                    "script_duration": script.estimated_duration_sec,
                })

                # Отправляем thumbnail пользователю
                if Path(thumb_path).exists():
                    with open(thumb_path, "rb") as f:
                        await context.bot.send_photo(
                            chat_id=update.effective_chat.id,
                            photo=f,
                            caption=(
                                f"🎬 <b>Видео готово!</b>\n\n"
                                f"📌 Тема: {topic_text}\n"
                                f"⏱️ Длина: ~{script.estimated_duration_sec//60} мин\n"
                                f"📊 Статус: {'✅ Видео собрано' if video_ok else '🖼️ Превью + Сценарий'}\n"
                                f"🆔 ID: <code>{job_id}</code>"
                            ),
                            parse_mode=ParseMode.HTML,
                            reply_markup=InlineKeyboardMarkup([
                                [InlineKeyboardButton("🎬 YouTube меню", callback_data="yt_menu")],
                                [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
                            ]),
                        )

            except Exception as e:
                self.db.update_job(job_id, status="failed", error=str(e))
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=f"❌ Ошибка: {str(e)[:100]}",
                )

            if i < count - 1:
                await asyncio.sleep(self.cfg.DELAY_BETWEEN_SEC)

        # Итог
        ok = sum(1 for r in results if r["status"] in ("assembled", "uploaded"))
        await message.edit_text(
            f"🎉 <b>Pipeline завершён!</b>\n\n"
            f"✅ Готово: {ok}/{count}\n"
            f"📁 Файлы сохранены в output/",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🎬 YouTube меню", callback_data="yt_menu")],
                [InlineKeyboardButton("📊 История",      callback_data="yt_history")],
                [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
            ]),
        )

    # ── ИСТОРИЯ ─────────────────────────────────────────────

    async def history(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        user_id = update.effective_user.id
        jobs = self.db.get_user_jobs(user_id, limit=10)

        if not jobs:
            await query.edit_message_text(
                "📋 <b>История пуста</b>\n\nЗапусти первый pipeline!",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🚀 Запустить", callback_data="yt_run")],
                    [InlineKeyboardButton("🏠 Назад",     callback_data="yt_menu")],
                ]),
            )
            return

        text = "📋 <b>Последние задачи:</b>\n\n"
        for j in jobs:
            st = {"uploaded": "✅", "assembled": "🎬", "failed": "❌", "scripted": "📝"}.get(j["status"], "⏳")
            date = j["created_at"][:10]
            topic = j["topic"][:40] + "…" if len(j["topic"]) > 40 else j["topic"]
            url_part = f"\n    🔗 <a href='{j['youtube_url']}'>YouTube</a>" if j.get("youtube_url") else ""
            text += f"{st} <b>{topic}</b>\n    {date}{url_part}\n\n"

        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML, disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🏠 Назад", callback_data="yt_menu")]
            ]),
        )

    # ── НИША ────────────────────────────────────────────────

    async def select_niche(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        await query.edit_message_text(
            "🎯 <b>Выбери нишу канала:</b>",
            parse_mode=ParseMode.HTML,
            reply_markup=niche_keyboard(),
        )

    async def set_niche(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        niche = query.data.replace("niche_", "")
        user_id = update.effective_user.id
        self.db.update_setting(user_id, "niche", niche)
        label = NICHES.get(niche, niche)
        await query.edit_message_text(
            f"✅ <b>Ниша установлена:</b> {label}",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🎬 YouTube меню", callback_data="yt_menu")]
            ]),
        )

    # ── ДАШБОРД ─────────────────────────────────────────────

    async def dashboard(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        user_id = update.effective_user.id
        stats = self.db.get_yt_stats()
        jobs  = self.db.get_user_jobs(user_id, limit=3)

        text = (
            f"📊 <b>YouTube Статистика</b>\n\n"
            f"📹 Всего создано:  {stats['total']}\n"
            f"✅ Загружено:      {stats['uploaded']}\n"
            f"❌ Ошибок:         {stats['failed']}\n"
            f"👁️ Просмотров:     {stats['views']:,}\n\n"
        )
        if jobs:
            text += "<b>Последние 3:</b>\n"
            for j in jobs:
                st = {"uploaded": "✅", "assembled": "🎬", "failed": "❌"}.get(j["status"], "⏳")
                text += f"  {st} {j['topic'][:35]}\n"

        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 История", callback_data="yt_history")],
                [InlineKeyboardButton("🏠 Назад",   callback_data="yt_menu")],
            ]),
        )
