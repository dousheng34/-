"""
🎬 VIDEO ASSEMBLER MODULE
Собирает готовое видео из: аудио + картинки + субтитры + переходы
Движок: MoviePy + Pillow
"""

import os
import re
import math
import logging
import textwrap
import requests
from pathlib import Path
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger("VideoAssembler")

# Разрешения видео
RESOLUTIONS = {
    "1080p": (1920, 1080),
    "720p":  (1280, 720),
    "shorts": (1080, 1920),   # YouTube Shorts (вертикальное)
    "4k":    (3840, 2160),
}

# Цветовые схемы для фонов
COLOR_SCHEMES = {
    "dark":     {"bg": (15, 15, 25),     "text": (255, 255, 255), "accent": (99, 102, 241)},
    "light":    {"bg": (250, 250, 255),  "text": (30, 30, 30),   "accent": (79, 70, 229)},
    "red":      {"bg": (20, 5, 5),       "text": (255, 230, 230), "accent": (239, 68, 68)},
    "gold":     {"bg": (10, 8, 0),       "text": (255, 240, 200), "accent": (234, 179, 8)},
    "green":    {"bg": (5, 20, 10),      "text": (220, 255, 230), "accent": (34, 197, 94)},
    "blue":     {"bg": (5, 10, 30),      "text": (220, 230, 255), "accent": (59, 130, 246)},
    "purple":   {"bg": (15, 5, 25),      "text": (240, 220, 255), "accent": (168, 85, 247)},
}


class VideoAssembler:
    """Сборщик видео из компонентов"""

    def __init__(
        self,
        resolution: str = "1080p",
        fps: int = 30,
        color_scheme: str = "dark",
        font_path: Optional[str] = None,
        unsplash_key: str = "",
        pexels_key: str = "",
    ):
        self.w, self.h = RESOLUTIONS.get(resolution, (1920, 1080))
        self.fps = fps
        self.colors = COLOR_SCHEMES.get(color_scheme, COLOR_SCHEMES["dark"])
        self.font_path = font_path
        self.unsplash_key = unsplash_key or os.getenv("UNSPLASH_ACCESS_KEY", "")
        self.pexels_key   = pexels_key   or os.getenv("PEXELS_API_KEY", "")
        self.session = requests.Session()
        self.session.headers["User-Agent"] = "AI-YouTube-Bot/4.0"

    # ────────────────────────────────────────────────
    #  ФОНОВЫЕ ИЗОБРАЖЕНИЯ
    # ────────────────────────────────────────────────

    def fetch_image_unsplash(self, query: str, save_path: str) -> bool:
        """Скачивает релевантное фото с Unsplash"""
        if not self.unsplash_key:
            return False
        try:
            url = "https://api.unsplash.com/photos/random"
            params = {
                "query": query,
                "orientation": "landscape" if self.w > self.h else "portrait",
                "client_id": self.unsplash_key,
            }
            r = self.session.get(url, params=params, timeout=15)
            if r.status_code == 200:
                img_url = r.json()["urls"]["regular"]
                img_r = self.session.get(img_url, timeout=30)
                with open(save_path, "wb") as f:
                    f.write(img_r.content)
                logger.info(f"Unsplash: {query} → {save_path}")
                return True
        except Exception as e:
            logger.warning(f"Unsplash: {e}")
        return False

    def fetch_image_pexels(self, query: str, save_path: str) -> bool:
        """Скачивает фото с Pexels"""
        if not self.pexels_key:
            return False
        try:
            url = "https://api.pexels.com/v1/search"
            params = {"query": query, "per_page": 5, "page": 1}
            headers = {"Authorization": self.pexels_key}
            r = self.session.get(url, params=params, headers=headers, timeout=15)
            if r.status_code == 200:
                photos = r.json().get("photos", [])
                if photos:
                    import random
                    photo = random.choice(photos[:3])
                    img_url = photo["src"]["large2x"]
                    img_r = self.session.get(img_url, timeout=30)
                    with open(save_path, "wb") as f:
                        f.write(img_r.content)
                    logger.info(f"Pexels: {query} → {save_path}")
                    return True
        except Exception as e:
            logger.warning(f"Pexels: {e}")
        return False

    def create_gradient_frame(
        self,
        text: str = "",
        subtitle: str = "",
        section_num: int = 0,
        total_sections: int = 1,
    ):
        """
        Создаёт красивый кадр с градиентом и текстом через Pillow.
        Используется если нет внешних изображений.
        """
        try:
            from PIL import Image, ImageDraw, ImageFont, ImageFilter
            import numpy as np

            img = Image.new("RGB", (self.w, self.h), color=self.colors["bg"])
            draw = ImageDraw.Draw(img)

            # Градиентная полоса сверху
            for y in range(8):
                alpha = 1 - y / 8
                r = int(self.colors["accent"][0] * alpha)
                g = int(self.colors["accent"][1] * alpha)
                b = int(self.colors["accent"][2] * alpha)
                draw.rectangle([(0, y), (self.w, y)], fill=(r, g, b))

            # Прогресс-бар секции
            progress = (section_num + 1) / max(total_sections, 1)
            bar_w = int(self.w * progress)
            bar_y = self.h - 8
            draw.rectangle([(0, bar_y), (self.w, self.h)], fill=(30, 30, 40))
            draw.rectangle([(0, bar_y), (bar_w, self.h)], fill=self.colors["accent"])

            # Загружаем шрифт
            try:
                if self.font_path and Path(self.font_path).exists():
                    font_lg = ImageFont.truetype(self.font_path, size=int(self.h * 0.055))
                    font_sm = ImageFont.truetype(self.font_path, size=int(self.h * 0.028))
                    font_xs = ImageFont.truetype(self.font_path, size=int(self.h * 0.022))
                else:
                    font_lg = ImageFont.load_default()
                    font_sm = ImageFont.load_default()
                    font_xs = ImageFont.load_default()
            except Exception:
                font_lg = ImageFont.load_default()
                font_sm = ImageFont.load_default()
                font_xs = ImageFont.load_default()

            # Акцентная линия
            line_x = int(self.w * 0.08)
            line_y1 = int(self.h * 0.25)
            line_y2 = int(self.h * 0.75)
            draw.rectangle(
                [(line_x, line_y1), (line_x + 6, line_y2)],
                fill=self.colors["accent"]
            )

            # Основной текст (обёртка по ширине)
            margin_x = int(self.w * 0.12)
            max_w_chars = int((self.w - margin_x * 2) / (self.h * 0.055 * 0.55))
            wrapped = textwrap.fill(text, width=max(max_w_chars, 20))

            text_y = int(self.h * 0.35)
            for line in wrapped.split("\n"):
                draw.text((margin_x, text_y), line,
                          font=font_lg, fill=self.colors["text"])
                text_y += int(self.h * 0.07)

            # Подзаголовок
            if subtitle:
                sub_wrapped = textwrap.fill(subtitle, width=max_w_chars + 15)
                sub_y = int(self.h * 0.72)
                for line in sub_wrapped.split("\n"):
                    draw.text((margin_x, sub_y), line,
                              font=font_sm, fill=(*self.colors["accent"], 200))
                    sub_y += int(self.h * 0.038)

            # Нижний брендинг
            draw.text(
                (int(self.w * 0.85), int(self.h * 0.94)),
                "youtube.com/@channel",
                font=font_xs,
                fill=(100, 100, 120),
            )

            return img

        except ImportError:
            logger.warning("Pillow не установлен: pip install pillow")
            return None

    # ────────────────────────────────────────────────
    #  СБОРКА ВИДЕО
    # ────────────────────────────────────────────────

    def assemble_video(
        self,
        audio_path: str,
        output_path: str,
        sections: List[Dict],
        images_dir: Optional[str] = None,
        add_subtitles: bool = True,
        add_intro_card: bool = True,
        title: str = "",
        color_scheme: str = "dark",
    ) -> bool:
        """
        Собирает финальное видео:
        - Берёт длительность из аудио
        - Делит на секции
        - На каждую секцию — фото или градиентный кадр
        - Добавляет текст секции
        - Склеивает с аудио
        """
        try:
            from moviepy.editor import (
                AudioFileClip, ImageClip, TextClip,
                CompositeVideoClip, concatenate_videoclips,
                ColorClip,
            )
            from PIL import Image
            import numpy as np
        except ImportError as e:
            logger.error(f"moviepy/PIL не установлен: {e}")
            return False

        try:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)

            # Загружаем аудио
            audio = AudioFileClip(audio_path)
            total_duration = audio.duration
            logger.info(f"Аудио: {total_duration:.1f} сек = {total_duration/60:.1f} мин")

            # Делим время по секциям
            n_sections = max(len(sections), 1)
            section_duration = total_duration / n_sections

            clips = []
            self.colors = COLOR_SCHEMES.get(color_scheme, COLOR_SCHEMES["dark"])

            for i, section in enumerate(sections):
                sec_title   = section.get("title", f"Часть {i+1}")
                sec_content = section.get("content", "")
                dur = section.get("duration_sec", section_duration)

                # Ограничиваем длительность
                if i == n_sections - 1:
                    dur = total_duration - sum(
                        sections[j].get("duration_sec", section_duration)
                        for j in range(i)
                    )
                    dur = max(dur, 5)

                # Ищем изображение
                bg_frame = None
                if images_dir:
                    for ext in ["jpg", "jpeg", "png", "webp"]:
                        candidate = Path(images_dir) / f"section_{i:02d}.{ext}"
                        if candidate.exists():
                            bg_frame = str(candidate)
                            break

                # Создаём кадр
                if bg_frame:
                    clip = ImageClip(bg_frame).set_duration(dur)
                    clip = clip.resize((self.w, self.h))
                else:
                    # Генерируем градиентный кадр
                    pil_img = self.create_gradient_frame(
                        text=sec_title,
                        subtitle=sec_content[:120] + "..." if len(sec_content) > 120 else sec_content,
                        section_num=i,
                        total_sections=n_sections,
                    )
                    if pil_img:
                        arr = np.array(pil_img)
                        clip = ImageClip(arr).set_duration(dur)
                    else:
                        # Fallback — чёрный экран
                        clip = ColorClip(
                            size=(self.w, self.h),
                            color=self.colors["bg"]
                        ).set_duration(dur)

                # Лёгкое движение камеры (Ken Burns effect)
                clip = clip.resize(lambda t: 1 + 0.02 * t / dur)
                clips.append(clip)

            if not clips:
                logger.error("Нет клипов для сборки!")
                return False

            # Склеиваем видео
            logger.info(f"Склейка {len(clips)} клипов...")
            final_video = concatenate_videoclips(clips, method="compose")
            final_video = final_video.set_audio(audio)

            # Экспорт
            logger.info(f"Экспорт видео → {output_path}")
            final_video.write_videofile(
                output_path,
                fps=self.fps,
                codec="libx264",
                audio_codec="aac",
                preset="fast",
                audio_bitrate="192k",
                temp_audiofile="tmp_audio.m4a",
                remove_temp=True,
                logger=None,     # отключаем verbose moviepy
            )

            # Cleanup
            audio.close()
            final_video.close()
            for c in clips:
                c.close()

            logger.info(f"✅ Видео готово: {output_path}")
            return True

        except Exception as e:
            logger.error(f"assemble_video: {e}", exc_info=True)
            return False

    # ────────────────────────────────────────────────
    #  THUMBNAIL ГЕНЕРАТОР
    # ────────────────────────────────────────────────

    def create_thumbnail(
        self,
        title: str,
        output_path: str,
        color_scheme: str = "dark",
        emoji: str = "🔥",
        background_image: Optional[str] = None,
    ) -> bool:
        """
        Создаёт кликабельное превью для YouTube.
        Размер: 1280x720 (стандарт YouTube)
        """
        try:
            from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
            import numpy as np

            thumb_w, thumb_h = 1280, 720
            colors = COLOR_SCHEMES.get(color_scheme, COLOR_SCHEMES["dark"])

            # Базовый фон
            if background_image and Path(background_image).exists():
                img = Image.open(background_image).convert("RGB")
                img = img.resize((thumb_w, thumb_h), Image.LANCZOS)
                # Затемняем
                enhancer = ImageEnhance.Brightness(img)
                img = enhancer.enhance(0.4)
                # Блюр
                img = img.filter(ImageFilter.GaussianBlur(radius=3))
            else:
                img = Image.new("RGB", (thumb_w, thumb_h), color=colors["bg"])

            draw = ImageDraw.Draw(img)

            # Градиент снизу
            for y in range(thumb_h // 2, thumb_h):
                alpha = (y - thumb_h // 2) / (thumb_h // 2)
                overlay_r = int(colors["bg"][0] * alpha * 0.9)
                overlay_g = int(colors["bg"][1] * alpha * 0.9)
                overlay_b = int(colors["bg"][2] * alpha * 0.9)
                draw.rectangle(
                    [(0, y), (thumb_w, y)],
                    fill=(overlay_r, overlay_g, overlay_b)
                )

            # Акцентная плашка
            draw.rectangle(
                [(40, thumb_h - 100), (thumb_w - 40, thumb_h - 60)],
                fill=colors["accent"]
            )

            # Загружаем шрифт
            try:
                if self.font_path and Path(self.font_path).exists():
                    font_title = ImageFont.truetype(self.font_path, 72)
                    font_sub   = ImageFont.truetype(self.font_path, 36)
                    font_badge = ImageFont.truetype(self.font_path, 30)
                else:
                    font_title = ImageFont.load_default()
                    font_sub   = ImageFont.load_default()
                    font_badge = ImageFont.load_default()
            except:
                font_title = ImageFont.load_default()
                font_sub   = ImageFont.load_default()
                font_badge = ImageFont.load_default()

            # Заголовок (перенос по словам)
            words = title.split()
            lines = []
            current_line = ""
            for word in words:
                test_line = (current_line + " " + word).strip()
                # Примерная ширина
                if len(test_line) * 38 < thumb_w - 100:
                    current_line = test_line
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = word
            if current_line:
                lines.append(current_line)

            # Тень для текста
            y_start = int(thumb_h * 0.25) if len(lines) <= 2 else int(thumb_h * 0.15)
            for line in lines[:3]:
                # Тень
                draw.text((62, y_start + 3), line, font=font_title, fill=(0, 0, 0, 128))
                # Основной текст
                draw.text((60, y_start), line, font=font_title, fill=colors["text"])
                y_start += 85

            # Значок "2026"
            draw.rectangle([(40, 40), (180, 90)], fill=colors["accent"])
            draw.text((55, 50), "2026", font=font_badge, fill=(255, 255, 255))

            # Эмодзи / бейдж в правом углу
            try:
                draw.text((thumb_w - 120, 30), emoji, font=font_title, fill=colors["text"])
            except:
                pass

            # Нижняя надпись
            draw.text(
                (60, thumb_h - 92),
                "СМОТРИ ДО КОНЦА 👇",
                font=font_sub,
                fill=(255, 255, 255),
            )

            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(output_path, "JPEG", quality=95)
            logger.info(f"✅ Thumbnail создан: {output_path}")
            return True

        except ImportError:
            logger.warning("Pillow не установлен: pip install pillow")
            return False
        except Exception as e:
            logger.error(f"create_thumbnail: {e}")
            return False
