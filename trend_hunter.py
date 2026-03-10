"""
🔍 TREND HUNTER MODULE
Автоматически находит горячие темы для видео
Источники: Google Trends RSS, YouTube Search, Reddit, NewsAPI
"""

import re
import time
import random
import hashlib
import logging
import requests
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Optional
from urllib.parse import quote

logger = logging.getLogger("TrendHunter")

# Горячие ниши 2026 и их ключевые слова
NICHE_KEYWORDS = {
    "finance":      ["заработок 2026", "инвестиции", "криптовалюта", "пассивный доход", "акции", "недвижимость"],
    "tech":         ["искусственный интеллект", "нейросети", "ChatGPT", "новые технологии 2026", "гаджеты"],
    "gaming":       ["лучшие игры 2026", "прохождение", "обзор игры", "киберспорт", "новинки игр"],
    "horror":       ["страшные истории", "мистика", "паранормальное", "топ страшных фактов"],
    "motivation":   ["мотивация 2026", "успех", "саморазвитие", "психология успеха", "цели"],
    "health":       ["здоровье 2026", "похудение", "спорт дома", "правильное питание", "ЗОЖ"],
    "history":      ["история России", "интересные факты", "тайны истории", "великие личности"],
    "news":         ["новости 2026", "события дня", "что происходит", "главные новости"],
    "business":     ["бизнес идеи 2026", "стартап", "предпринимательство", "как открыть бизнес"],
    "education":    ["обучение", "навыки будущего", "программирование с нуля", "как научиться"],
}

VIDEO_TITLE_TEMPLATES = {
    "finance":   [
        "Как заработать ${amount}$ за {period} — Реальный способ {year}",
        "Топ {n} способов пассивного дохода в {year}",
        "{n} финансовых ошибок, которые делают все",
        "Я вложил ${amount}$ в {asset} — вот что вышло через {period}",
    ],
    "tech":      [
        "Топ {n} нейросетей {year} которые изменят всё",
        "ИИ уже делает это — {fact}",
        "{n} технологий которые появятся через {period}",
        "Как ИИ изменит {industry} к {year}",
    ],
    "gaming":    [
        "Топ {n} игр {year} которые стоит пройти",
        "Секреты {game} которые знают единицы",
        "{game} — полное прохождение {year}",
    ],
    "horror":    [
        "Топ {n} самых страшных мест России",
        "{n} жутких историй которые оказались правдой",
        "Паранормальное в {city} — это реально",
    ],
    "motivation": [
        "{n} привычек богатых людей которые изменят вашу жизнь",
        "Почему 99% людей никогда не достигнут успеха",
        "Я изменил одну привычку — вот что случилось через {period}",
    ],
}


class TrendHunter:
    """Охотник за трендами"""

    def __init__(self, niche: str = "tech", language: str = "ru"):
        self.niche = niche
        self.language = language
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })

    def get_google_trends(self, geo: str = "RU") -> List[Dict]:
        """Парсит Google Trends RSS ленту"""
        topics = []
        url = f"https://trends.google.com/trending/rss?geo={geo}"

        try:
            resp = self.session.get(url, timeout=10)
            root = ET.fromstring(resp.content)
            ns = {"ht": "https://trends.google.com/trending/rss"}

            for item in root.findall(".//item"):
                title_el = item.find("title")
                traffic_el = item.find("ht:approx_traffic", ns)
                if title_el is not None:
                    topics.append({
                        "title": title_el.text or "",
                        "traffic": traffic_el.text if traffic_el is not None else "N/A",
                        "source": "google_trends",
                    })
            logger.info(f"Google Trends: найдено {len(topics)} тем")
        except Exception as e:
            logger.warning(f"Google Trends недоступен: {e}")

        return topics[:10]

    def get_youtube_trending(self, api_key: str = "", region: str = "RU") -> List[Dict]:
        """Получает трендовые видео YouTube через API"""
        if not api_key:
            return self._mock_youtube_trends()

        url = "https://www.googleapis.com/youtube/v3/videos"
        params = {
            "part": "snippet,statistics",
            "chart": "mostPopular",
            "regionCode": region,
            "maxResults": 20,
            "key": api_key,
        }
        try:
            resp = self.session.get(url, params=params, timeout=10)
            data = resp.json()
            topics = []
            for item in data.get("items", []):
                sn = item["snippet"]
                st = item["statistics"]
                topics.append({
                    "title": sn["title"],
                    "channel": sn["channelTitle"],
                    "views": int(st.get("viewCount", 0)),
                    "category": sn.get("categoryId", ""),
                    "source": "youtube_trending",
                })
            return topics
        except Exception as e:
            logger.warning(f"YouTube Trending API: {e}")
            return self._mock_youtube_trends()

    def _mock_youtube_trends(self) -> List[Dict]:
        """Fallback — мок данные если нет API"""
        return [
            {"title": f"Топ {random.randint(5,20)} {kw} 2026", "views": random.randint(100000, 5000000), "source": "mock"}
            for kw in NICHE_KEYWORDS.get(self.niche, ["интересные факты"])[:5]
        ]

    def get_reddit_trends(self, subreddits: Optional[List[str]] = None) -> List[Dict]:
        """Получает горячие посты Reddit"""
        if subreddits is None:
            subreddits = {
                "tech": ["technology", "artificial", "MachineLearning"],
                "finance": ["investing", "personalfinance", "CryptoCurrency"],
                "gaming": ["gaming", "Games"],
                "horror": ["nosleep", "creepypasta"],
            }.get(self.niche, ["popular"])

        topics = []
        for sub in subreddits[:2]:
            try:
                url = f"https://www.reddit.com/r/{sub}/hot.json?limit=10"
                resp = self.session.get(url, timeout=10)
                data = resp.json()
                for post in data["data"]["children"]:
                    d = post["data"]
                    if not d.get("stickied") and d.get("score", 0) > 1000:
                        topics.append({
                            "title": d["title"],
                            "score": d["score"],
                            "comments": d.get("num_comments", 0),
                            "source": f"reddit/{sub}",
                        })
                time.sleep(1)
            except Exception as e:
                logger.warning(f"Reddit r/{sub}: {e}")

        return topics[:10]

    def generate_video_topic(self, trends: Optional[List[Dict]] = None) -> Dict:
        """
        На основе трендов генерирует идею для видео.
        Возвращает: title, keywords, description_hint, tags
        """
        if not trends:
            trends = self.get_google_trends() + self._mock_youtube_trends()

        # Берём топ тренд
        trend = random.choice(trends[:5]) if trends else {"title": "Интересные факты 2026"}
        base_title = trend["title"]

        # Выбираем шаблон заголовка
        templates = VIDEO_TITLE_TEMPLATES.get(self.niche, ["{topic} — Полный обзор {year}"])
        template = random.choice(templates)

        title = template.format(
            topic=base_title,
            n=random.choice([5, 7, 10, 15, 20]),
            year=2026,
            period=random.choice(["месяц", "3 месяца", "год"]),
            amount=random.choice([1000, 5000, 10000, 50000]),
            asset=random.choice(["биткоин", "акции", "крипту", "недвижимость"]),
            game=base_title,
            city=random.choice(["Москве", "Питере", "Екатеринбурге"]),
            fact="узнаешь в конце",
            industry=random.choice(["медицину", "образование", "работу"]),
        )

        keywords = NICHE_KEYWORDS.get(self.niche, []) + [base_title]

        return {
            "title": title,
            "base_topic": base_title,
            "keywords": keywords[:10],
            "niche": self.niche,
            "source_trend": trend,
            "tags": [kw.replace(" ", "").lower() for kw in keywords[:15]],
        }

    def find_best_topics(self, count: int = 5) -> List[Dict]:
        """Возвращает N лучших тем для видео"""
        all_trends = []

        with_spinner = True
        try:
            from rich.console import Console
            c = Console()
            with c.status("[cyan]🔍 Ищем трендовые темы...[/cyan]"):
                all_trends.extend(self.get_google_trends())
                time.sleep(0.5)
                all_trends.extend(self.get_reddit_trends())
                time.sleep(0.5)
        except Exception:
            all_trends.extend(self._mock_youtube_trends())

        topics = []
        seen = set()
        for _ in range(count):
            topic = self.generate_video_topic(all_trends or None)
            key = topic["title"][:30]
            if key not in seen:
                seen.add(key)
                topics.append(topic)

        return topics
