FROM python:3.11-slim

# Системные зависимости
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsm6 \
    libxext6 \
    libfontconfig1 \
    fonts-dejavu-core \
    curl \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Зависимости Python
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Код приложения
COPY . .

# Папки
RUN mkdir -p logs data output/scripts output/audio output/videos output/thumbnails

# Порт для Koyeb webhook
EXPOSE 8080

# Запуск
CMD ["python", "bot_webhook.py"]
