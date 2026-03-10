"""
✍️ SCRIPT WRITER MODULE
Пишет полноценный сценарий видео через OpenAI GPT-4o
Включает: хук, основной контент, CTA, тайм-коды
"""

import os
import re
import json
import logging
from typing import Dict, List, Optional
from dataclasses import dataclass

logger = logging.getLogger("ScriptWriter")


@dataclass
class VideoScript:
    title: str
    hook: str                  # первые 5-10 секунд — цепляет зрителя
    intro: str                 # вступление 15-20 сек
    sections: List[Dict]       # основные блоки контента
    outro: str                 # завершение с CTA
    full_text: str             # весь текст для озвучки
    timestamps: List[Dict]     # тайм-коды
    description: str           # описание для YouTube
    tags: List[str]
    estimated_duration_sec: int


SYSTEM_PROMPT = """Ты профессиональный сценарист YouTube-каналов с опытом 10 лет.
Ты пишешь сценарии для FACELESS каналов (без показа лица).
Стиль: динамичный, захватывающий, с паузами для монтажа.

Правила:
- Хук должен захватить внимание за ПЕРВЫЕ 5 секунд
- Используй числа, факты, интригу
- Каждая секция = 45-90 секунд
- Добавляй [ПАУЗА], [ФОТО], [ВИДЕО], [ТЕКСТ НА ЭКРАНЕ] для монтажёра
- В конце всегда CTA (подписка, лайк, комментарий)
- Язык: живой, разговорный, НЕ как статья
- Длина видео: 5-10 минут (оптимально для монетизации)
"""

SCRIPT_PROMPT_TEMPLATE = """
Напиши профессиональный сценарий YouTube видео.

Тема: {topic}
Ниша: {niche}
Стиль: {style}
Целевая аудитория: {audience}
Язык: {language}
Ключевые слова для SEO: {keywords}

Верни ТОЛЬКО валидный JSON без лишнего текста в формате:
{{
  "hook": "текст хука (5-10 секунд)",
  "intro": "вступление 15-20 секунд",
  "sections": [
    {{
      "title": "Название раздела",
      "content": "Полный текст раздела с [метками] для монтажа",
      "duration_sec": 60
    }}
  ],
  "outro": "завершение с CTA",
  "description": "описание для YouTube (с эмодзи, хештегами, 500+ символов)",
  "tags": ["тег1", "тег2", "тег3"],
  "estimated_duration_sec": 480
}}
"""


class ScriptWriter:
    """AI сценарист видео"""

    def __init__(self, api_key: str = "", model: str = "gpt-4o"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model
        self.client = None

        if self.api_key:
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
            except ImportError:
                logger.warning("openai не установлен: pip install openai")

    def write_script(
        self,
        topic: str,
        niche: str = "tech",
        style: str = "educational",
        audience: str = "18-35",
        language: str = "ru",
        keywords: Optional[List[str]] = None,
    ) -> VideoScript:
        """Генерирует полный сценарий видео"""

        if self.client:
            return self._write_with_gpt(topic, niche, style, audience, language, keywords or [])
        else:
            logger.warning("OpenAI API не настроен — используем шаблонный сценарий")
            return self._write_template(topic, niche, language, keywords or [])

    def _write_with_gpt(
        self, topic, niche, style, audience, language, keywords
    ) -> VideoScript:
        """Генерация через GPT-4o"""
        prompt = SCRIPT_PROMPT_TEMPLATE.format(
            topic=topic,
            niche=niche,
            style=style,
            audience=audience,
            language=language,
            keywords=", ".join(keywords[:10]),
        )

        logger.info(f"GPT-4o генерирует сценарий: {topic[:50]}")

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
                temperature=0.85,
                max_tokens=4000,
            )

            raw = response.choices[0].message.content.strip()

            # Извлекаем JSON
            json_match = re.search(r"\{.*\}", raw, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
            else:
                data = json.loads(raw)

            return self._parse_script_data(topic, data)

        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            return self._write_template(topic, niche, language, keywords)
        except Exception as e:
            logger.error(f"GPT ошибка: {e}")
            return self._write_template(topic, niche, language, keywords)

    def _parse_script_data(self, topic: str, data: Dict) -> VideoScript:
        """Парсит JSON ответ GPT в VideoScript"""
        sections = data.get("sections", [])

        # Собираем полный текст для озвучки
        full_parts = [
            data.get("hook", ""),
            data.get("intro", ""),
            *[s.get("content", "") for s in sections],
            data.get("outro", ""),
        ]
        full_text = "\n\n".join(p for p in full_parts if p)

        # Тайм-коды
        timestamps = []
        current_sec = 0
        timestamps.append({"time": "0:00", "label": "Вступление"})
        current_sec += 20
        for s in sections:
            mm = current_sec // 60
            ss = current_sec % 60
            timestamps.append({
                "time": f"{mm}:{ss:02d}",
                "label": s.get("title", ""),
            })
            current_sec += s.get("duration_sec", 60)
        timestamps.append({"time": f"{current_sec//60}:{current_sec%60:02d}", "label": "Заключение"})

        total_duration = data.get("estimated_duration_sec", current_sec + 30)

        return VideoScript(
            title=topic,
            hook=data.get("hook", ""),
            intro=data.get("intro", ""),
            sections=sections,
            outro=data.get("outro", ""),
            full_text=full_text,
            timestamps=timestamps,
            description=data.get("description", ""),
            tags=data.get("tags", []),
            estimated_duration_sec=total_duration,
        )

    def _write_template(
        self, topic: str, niche: str, language: str, keywords: List[str]
    ) -> VideoScript:
        """
        Шаблонный сценарий — работает БЕЗ API.
        Для демо и тестирования.
        """
        hook = (
            f"Стоп! Прежде чем ты уйдёшь — то что ты узнаешь в этом видео про «{topic}» "
            f"навсегда изменит твой взгляд на это. Остаёшься? Поехали!"
        )

        intro = (
            f"Привет! Сегодня мы разберём тему «{topic}» от А до Я. "
            f"Я собрал самую актуальную информацию на 2026 год, "
            f"чтобы ты сэкономил часы поисков. Поставь лайк если тема актуальна!"
        )

        sections = [
            {
                "title": f"Что такое {topic}?",
                "content": (
                    f"[ТЕКСТ НА ЭКРАНЕ: {topic.upper()}]\n"
                    f"Итак, начнём с основ. {topic} — это одна из самых важных тем в {niche} на сегодня. "
                    f"[ПАУЗА] По данным последних исследований, интерес к этой теме вырос на 300% за последний год. "
                    f"[ФОТО] И вот почему это важно именно для тебя..."
                ),
                "duration_sec": 75,
            },
            {
                "title": "Главное что нужно знать",
                "content": (
                    f"[ТЕКСТ НА ЭКРАНЕ: ГЛАВНОЕ]\n"
                    f"Первый ключевой момент — [ПАУЗА] {keywords[0] if keywords else topic}. "
                    f"Большинство людей не знают об этом, а зря. Смотри внимательно... "
                    f"[ВИДЕО] Вот как это работает на практике в реальных условиях 2026 года."
                ),
                "duration_sec": 90,
            },
            {
                "title": "Практические советы",
                "content": (
                    f"[ТЕКСТ НА ЭКРАНЕ: ТОП СОВЕТЫ]\n"
                    f"А теперь — конкретные шаги. [ПАУЗА]\n"
                    f"Первое: всегда начинай с {keywords[1] if len(keywords) > 1 else 'планирования'}.\n"
                    f"[ПАУЗА] Второе: используй {keywords[2] if len(keywords) > 2 else 'правильные инструменты'}.\n"
                    f"[ПАУЗА] Третье: следи за результатами каждую неделю.\n"
                    f"[ФОТО] Вот реальный пример как это работает..."
                ),
                "duration_sec": 100,
            },
            {
                "title": "Частые ошибки",
                "content": (
                    f"[ТЕКСТ НА ЭКРАНЕ: ❌ ОШИБКИ]\n"
                    f"Теперь поговорим об ошибках которые совершают 90% людей. [ПАУЗА]\n"
                    f"Ошибка №1 — думать что {topic} это сложно. На самом деле нет. [ВИДЕО]\n"
                    f"Ошибка №2 — откладывать на потом. Начни сегодня — результат будет уже через месяц.\n"
                    f"[ПАУЗА] Ошибка №3 — делать всё одному без системы и инструментов."
                ),
                "duration_sec": 80,
            },
            {
                "title": "Результаты и перспективы",
                "content": (
                    f"[ТЕКСТ НА ЭКРАНЕ: РЕЗУЛЬТАТЫ 2026]\n"
                    f"Что ты получишь если применишь всё что узнал сегодня? [ПАУЗА]\n"
                    f"По опыту тысяч людей — уже через 30 дней ты заметишь разницу.\n"
                    f"[ФОТО] Вот реальные цифры и результаты людей которые это внедрили.\n"
                    f"[ВИДЕО] И это только начало — в 2026 году возможности только растут!"
                ),
                "duration_sec": 85,
            },
        ]

        outro = (
            f"Вот и всё! Теперь ты знаешь всё о теме «{topic}}». "
            f"[ПАУЗА] Если это видео было полезным — поставь лайк, это очень помогает каналу. "
            f"Подпишись чтобы не пропустить следующие видео — выходят каждую неделю. "
            f"[ТЕКСТ НА ЭКРАНЕ: ПОДПИСАТЬСЯ 🔔] Пиши в комментариях что тебе было самым полезным!"
        )

        full_text = "\n\n".join([hook, intro] + [s["content"] for s in sections] + [outro])

        timestamps = [{"time": "0:00", "label": "Вступление"}]
        t = 20
        for s in sections:
            timestamps.append({"time": f"{t//60}:{t%60:02d}", "label": s["title"]})
            t += s["duration_sec"]
        timestamps.append({"time": f"{t//60}:{t%60:02d}", "label": "Заключение"})

        desc_tags = " ".join(f"#{kw.replace(' ','')}" for kw in keywords[:5])
        description = (
            f"📺 {topic}\n\n"
            f"В этом видео разбираем тему «{topic}» максимально подробно.\n\n"
            f"📌 ЧТО В ВИДЕО:\n" +
            "\n".join(f"► {s['title']}" for s in sections) +
            f"\n\n🔔 Подписывайся на канал — новые видео каждую неделю!\n"
            f"👍 Ставь лайк если видео было полезным!\n\n"
            f"{desc_tags} #{niche} #2026"
        )

        return VideoScript(
            title=topic,
            hook=hook,
            intro=intro,
            sections=sections,
            outro=outro,
            full_text=full_text,
            timestamps=timestamps,
            description=description,
            tags=keywords[:15] + [niche, "2026"],
            estimated_duration_sec=sum(s["duration_sec"] for s in sections) + 60,
        )

    def save_script(self, script: VideoScript, output_dir: str = "output/scripts") -> str:
        """Сохраняет сценарий в файл"""
        import uuid
        Path_obj = __import__("pathlib").Path
        out = Path_obj(output_dir)
        out.mkdir(parents=True, exist_ok=True)

        safe_title = re.sub(r'[^\w\s-]', '', script.title)[:40].strip()
        fname = f"{safe_title}_{uuid.uuid4().hex[:6]}.json"
        fpath = out / fname

        data = {
            "title": script.title,
            "hook": script.hook,
            "intro": script.intro,
            "sections": script.sections,
            "outro": script.outro,
            "full_text": script.full_text,
            "timestamps": script.timestamps,
            "description": script.description,
            "tags": script.tags,
            "estimated_duration_sec": script.estimated_duration_sec,
        }

        with open(fpath, "w", encoding="utf-8") as f:
            import json
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"Сценарий сохранён: {fpath}")
        return str(fpath)
