# 🚀 ДЕПЛОЙ НА KOYEB — Пошаговая инструкция

## Почему Koyeb?

| Параметр | Koyeb Free |
|---|---|
| 💰 Цена | **БЕСПЛАТНО** |
| 🌐 HTTPS URL | ✅ Автоматически |
| 🐳 Docker | ✅ Поддерживается |
| 🔄 Авто-деплой | ✅ из GitHub |
| ⏰ Uptime | ✅ Всегда включён |
| 🌍 Регион | Frankfurt / Washington |
| 📊 RAM | 512 MB |
| ⚡ CPU | 0.1 vCPU |

---

## 📋 ЧТО НУЖНО ПЕРЕД НАЧАЛОМ

- [ ] Аккаунт на [koyeb.com](https://koyeb.com) (бесплатно)
- [ ] Аккаунт на [GitHub.com](https://github.com) (бесплатно)
- [ ] Токен бота от [@BotFather](https://t.me/BotFather)
- [ ] Твой Telegram ID (от [@userinfobot](https://t.me/userinfobot))

---

## 🔧 ШАГ 1 — Создай GitHub репозиторий

```bash
# 1. Создай новый репо на github.com
# 2. Загрузи файлы проекта:

git init
git add .
git commit -m "Initial commit — AI Content Master Bot"
git branch -M main
git remote add origin https://github.com/ТВОЙ_ЮЗЕРНЕЙМ/ai-content-bot.git
git push -u origin main
```

---

## 🤖 ШАГ 2 — Создай Telegram бота

1. Открой [@BotFather](https://t.me/BotFather)
2. Напиши `/newbot`
3. Имя: `AI Content Master`
4. Username: `mycontentmaster_bot`
5. Скопируй токен: `1234567890:AAHxxxxxx`

---

## 🌐 ШАГ 3 — Деплой на Koyeb

### 3.1 Зайди на koyeb.com

1. Нажми **"Create Service"**
2. Выбери **"GitHub"** (подключи аккаунт)
3. Выбери свой репозиторий `ai-content-bot`

### 3.2 Настройки сервиса

```
Name:          ai-content-bot
Branch:        main
Builder:       Dockerfile
Dockerfile:    Dockerfile
Run command:   (оставь пустым)
```

### 3.3 Настройки порта

```
Port:          8080
Protocol:      HTTP
Health check:  /health
```

### 3.4 Environment Variables

Нажми **"Environment Variables"** и добавь:

| Key | Value |
|---|---|
| `TELEGRAM_TOKEN` | `1234567890:AAHxxxxxxx` |
| `WEBHOOK_URL` | *(оставь пустым, заполним позже)* |
| `WEBHOOK_SECRET` | `my_secret_2026` |
| `ADMIN_IDS` | `123456789` |
| `OPENAI_API_KEY` | `sk-proj-xxxx` *(опционально)* |
| `ELEVENLABS_API_KEY` | `xxxx` *(опционально)* |

### 3.5 Нажми Deploy!

```
Koyeb начнёт сборку Docker образа (~3-5 минут)
```

---

## 🔗 ШАГ 4 — Установи Webhook URL

После деплоя Koyeb выдаст тебе URL вида:
```
https://ai-content-bot-xxxxx.koyeb.app
```

### 4.1 Обнови переменную WEBHOOK_URL

1. Koyeb → твой сервис → **Environment**
2. Измени `WEBHOOK_URL` на полученный URL:
   ```
   WEBHOOK_URL=https://ai-content-bot-xxxxx.koyeb.app
   ```
3. Нажми **Deploy** (редеплой)

### 4.2 Проверь webhook вручную

Открой в браузере:
```
https://api.telegram.org/botТВОЙ_ТОКЕН/getWebhookInfo
```

Должно быть:
```json
{
  "ok": true,
  "result": {
    "url": "https://ai-content-bot-xxxxx.koyeb.app/webhook",
    "has_custom_certificate": false,
    "pending_update_count": 0
  }
}
```

---

## ✅ ШАГ 5 — Проверка

1. Открой своего бота в Telegram
2. Напиши `/start`
3. Должно появиться главное меню!

---

## 🔄 АВТО-ДЕПЛОЙ при обновлении кода

```bash
# Любые изменения в коде:
git add .
git commit -m "update"
git push

# Koyeb автоматически пересобирает и деплоит!
```

---

## ⚠️ ВАЖНЫЕ МОМЕНТЫ

### Koyeb Free Tier ограничения:
- 2 сервиса бесплатно
- 512 MB RAM (хватает для бота)
- Нет sleep режима (бот всегда включён!)

### Для видео (MoviePy):
- MoviePy требует много RAM при сборке видео
- На free tier (512 MB) могут быть проблемы с длинными видео
- **Решение:** Делай короткие видео (3-5 мин) или апгрейд до $5.79/мес (2 GB RAM)

### База данных SQLite:
- SQLite файл хранится внутри контейнера
- При рестарте данные СБРАСЫВАЮТСЯ!
- **Решение для продакшна:** Подключи внешнюю БД (Supabase/Neon бесплатно)

---

## 🗄️ ПОДКЛЮЧЕНИЕ ВНЕШНЕЙ БД (Supabase — бесплатно)

```bash
# 1. Зайди на supabase.com → New Project
# 2. Настройки → Database → Connection string
# 3. Добавь в .env:
DATABASE_URL=postgresql://postgres:pass@db.xxxx.supabase.co:5432/postgres

# 4. Установи:
pip install asyncpg databases
```

---

## 📊 МОНИТОРИНГ

После деплоя в Koyeb доступны:
- **Logs** — реальные логи бота
- **Metrics** — CPU и RAM
- **Deployments** — история деплоев

```bash
# Смотреть логи через Koyeb CLI:
koyeb service logs ai-content-bot --follow
```

---

## 🚀 АЛЬТЕРНАТИВЫ KOYEB

| Платформа | Бесплатно | Особенность |
|---|---|---|
| **Koyeb** ✅ | 512 MB / 2 сервиса | Лучший вариант |
| **Railway** | $5 кредитов/мес | Простой деплой |
| **Render** | 512 MB | Засыпает через 15 мин |
| **Fly.io** | 3 VM бесплатно | Сложнее настроить |
| **VPS** | ~$3-5/мес | Полный контроль |

---

## 💡 ИТОГО — Весь процесс за 15 минут

```
1. GitHub репо         → 2 мин
2. BotFather токен     → 1 мин
3. Koyeb деплой        → 5 мин (сборка Docker)
4. Webhook URL         → 2 мин
5. Тест бота           → 1 мин
─────────────────────────────
ИТОГО:                ~ 11 мин
СТОИМОСТЬ:            $0 💚
```
