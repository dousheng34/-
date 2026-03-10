# 🤖 AI CONTENT MASTER BOT
> **Telegram бот** для полной автоматизации контента  
> YouTube Automation + Threads AutoResponder  
> by Skilled Builder | Gumloop AI | 2026

---

## 💰 РЫНОЧНАЯ СТОИМОСТЬ

| Платформа | Цена |
|---|---|
| Gumroad / LemonSqueezy | **$297 – $697** |
| Fiverr (установка + настройка) | **$200 – $500** |
| Личная продажа / Telegram | **$500 – $2,000** |
| SaaS подписка | **$29 – $97/мес** |

---

## ✅ ВОЗМОЖНОСТИ БОТА

### 🎬 YouTube Automation
| Функция | Описание |
|---|---|
| 🔍 Поиск трендов | Google Trends + Reddit — авто-темы |
| ✍️ GPT Сценарист | GPT-4o пишет полный сценарий с хуком и CTA |
| 🎙️ Синтез голоса | ElevenLabs (8 голосов) или Google TTS бесплатно |
| 🖼️ Thumbnail | Авто-генерация превью 1280×720 через Pillow |
| 🎬 Сборка видео | MoviePy + Ken Burns эффект + фото Unsplash/Pexels |
| 📤 Загрузка | Авто-загрузка на YouTube с расписанием |
| 📋 История | История всех задач с статусами |

### 📱 Threads AutoResponder
| Функция | Описание |
|---|---|
| 🔍 Мониторинг | Проверка новых постов каждые 60 сек |
| 🔑 Ключевые слова | Реагирует на посты с заданными словами |
| 🤖 AI Ответы | GPT генерирует умные ответы в нужном стиле |
| 🎨 Стили ответов | Дружелюбный / Проф / Весёлый / Краткий / С вопросом |
| 📊 Статистика | Счётчик ответов и топ ключевых слов |
| 🧪 Тест | Предпросмотр ответа перед запуском |

### ⚙️ Управление
- Все настройки прямо в боте (без редактирования файлов)
- SQLite база данных с историей
- Inline кнопки и удобное меню
- Уведомления о готовых видео с превью
- Admin панель со статистикой

---

## 🚀 УСТАНОВКА

### Шаг 1 — Клонируй и установи
```bash
git clone <repo>
cd TelegramBot_AIAutomation
pip install -r requirements.txt
```

### Шаг 2 — Создай бота
1. Открой [@BotFather](https://t.me/BotFather) в Telegram
2. `/newbot` → придумай имя и username
3. Скопируй токен

### Шаг 3 — Настрой .env
```bash
cp .env.example .env
nano .env
```

Заполни минимум:
```env
TELEGRAM_TOKEN=твой_токен_от_BotFather
ADMIN_IDS=твой_telegram_id
```

### Шаг 4 — Запуск
```bash
python bot.py
```

---

## 📂 СТРУКТУРА ПРОЕКТА

```
TelegramBot_AIAutomation/
│
├── bot.py                    ← 🚀 ЗАПУСК СЮДА
├── config.py                 ← Конфигурация
├── requirements.txt
├── .env.example              ← Пример .env
├── client_secret.json        ← (YouTube OAuth — создать)
│
├── handlers/
│   ├── start.py              ← /start, главное меню
│   ├── youtube.py            ← YouTube pipeline
│   ├── threads.py            ← Threads AutoResponder
│   ├── settings.py           ← Настройки
│   └── admin.py              ← Админ панель
│
├── database/
│   └── db.py                 ← SQLite база данных
│
├── modules/                  ← AI_YouTube_Automation модули
│   ├── trend_hunter.py
│   ├── script_writer.py
│   ├── voice_artist.py
│   └── video_assembler.py
│
├── data/
│   └── bot.db                ← База (создаётся автоматически)
│
├── output/
│   ├── scripts/              ← JSON сценарии
│   ├── audio/                ← MP3 файлы
│   ├── videos/               ← Готовые MP4
│   └── thumbnails/           ← Превью JPG
│
└── logs/
    └── bot.log               ← Логи бота
```

---

## 🔑 КАК ПОЛУЧИТЬ API КЛЮЧИ

### Telegram Bot Token
```
1. @BotFather → /newbot
2. Придумай имя и username (должен заканчиваться на Bot)
3. Скопируй токен вида: 1234567890:AAHxxxxxxxx
```

### Твой Telegram ID (для ADMIN_IDS)
```
1. Напиши @userinfobot
2. Он пришлёт твой ID
```

### OpenAI API Key
```
1. platform.openai.com → Sign Up
2. API Keys → Create new secret key
3. Скопируй ключ (начинается с sk-)
Стоимость: ~$0.01-0.05 за видео (GPT-4o-mini)
```

### ElevenLabs API Key
```
1. elevenlabs.io → Sign Up (бесплатно)
2. Profile Settings → API Key
Free: 10,000 символов/мес (~3-5 видео)
Платно: $5/мес — 30,000 символов
```

### Threads Access Token
```
1. developers.facebook.com → Создать приложение
2. Тип приложения: Business
3. Добавить продукт → Threads API
4. Инструменты → Graph API Explorer
5. Выбрать приложение → Генерировать токен
6. Разрешения: threads_basic, threads_content_publish, threads_manage_replies
7. Скопируй токен (EAABxxx...)
8. Также нужен Threads User ID (найти в настройках профиля)

В боте: Настройки → Threads Token
Формат: EAABxxxxx 123456789012345
(токен и user_id через пробел)
```

### YouTube OAuth (для загрузки видео)
```
1. console.cloud.google.com → Новый проект
2. APIs & Services → Library → YouTube Data API v3 → Enable
3. Credentials → Create → OAuth 2.0 Client ID
4. Тип: Desktop application
5. Скачай JSON → переименуй в client_secret.json
6. Положи рядом с bot.py
```

---

## 🤖 КОМАНДЫ БОТА

| Команда | Описание |
|---|---|
| `/start` | Главное меню |
| `/dashboard` | Статистика |
| `/help` | Помощь |
| `/cancel` | Отмена действия |
| `/admin` | Панель администратора |

---

## 📱 КАК ПОЛЬЗОВАТЬСЯ

### YouTube видео:
1. `/start` → 🎬 YouTube Automation
2. 🚀 Авто (из трендов) → выбери кол-во видео
3. Бот найдёт тренды, напишет сценарий, создаст голос и видео
4. Получишь превью в чат + уведомление о готовности

### Threads AutoResponder:
1. `/start` → 📱 Threads AutoResponder
2. Настройки → добавь Threads токен
3. Добавь ключевые слова (что мониторить)
4. 🟢 Запустить бота
5. Бот будет автоматически отвечать на посты

---

## ⚠️ ЛИМИТЫ

| Параметр | Free | Premium |
|---|---|---|
| Видео в день | 3 | Безлимит |
| Threads ответов | 50/день | Безлимит |
| Голоса | Google TTS | ElevenLabs |
| Поддержка | — | Приоритет |

---

## 🛠️ ДЕПЛОЙ НА СЕРВЕР

```bash
# VPS (Ubuntu/Debian)
sudo apt update && sudo apt install python3-pip -y
pip install -r requirements.txt

# Запуск в фоне через screen
screen -S bot
python bot.py
# Ctrl+A, D — свернуть

# Или через systemd
sudo nano /etc/systemd/system/aibot.service
```

```ini
[Unit]
Description=AI Content Master Bot
After=network.target

[Service]
WorkingDirectory=/home/user/TelegramBot_AIAutomation
ExecStart=/usr/bin/python3 bot.py
Restart=always
User=user

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable aibot && sudo systemctl start aibot
```

---

## 💡 СОВЕТЫ ПО ПРОДАЖЕ

1. **Gumroad** — выложи за $297. Добавь видео-демо бота
2. **Telegram канал** — покажи живой демо-бот покупателям
3. **Fiverr** — предлагай установку + настройку за $200-500
4. **Апсейл** — предлагай настройку под ключ за $500-1000
5. **Подписка** — сделай платный доступ к боту через Telegram Stars

---

## 📞 ПОДДЕРЖКА

Создано с ❤️ by **Skilled Builder** на платформе **Gumloop AI**  
Версия: 1.0 | Дата: 9 Март 2026
