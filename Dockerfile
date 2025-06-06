# Base image: Python 3.13 with system dependencies
FROM python:3.13-slim-bookworm

# Install Node.js 20
RUN apt-get update && apt-get install -y \
    curl \
    gnupg \
    gcc \
    libpq-dev \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*



# 1.3) Создаём системного пользователя 'app'
RUN addgroup --system app && adduser --system --ingroup app app

# 3.3) Создаём нужные директории и выставляем права
RUN mkdir -p /app /app/var /app/var/logs ./var ./var/logs ./var/redis ./var/redis/data ./var/postgres ./var/logs/celery ./static ./media ./staticfiles && \
    chown -R app:app /app /app/var /app/var/logs ./var ./var/logs ./var/redis ./var/redis/data ./var/postgres ./var/logs/celery ./static ./media ./staticfiles && \
    chmod -R 777 /app /app/var /app/var/logs ./var ./var/logs ./var/redis ./var/redis/data ./var/postgres ./var/logs/celery ./static ./media ./staticfiles

WORKDIR /app

# ───────────────────────────────────────────────────────────────────────────
# 2) Сборка фронтенда
#
#    Копируем только package.json/lock-файлы, чтобы кешировать слой с npm install:

COPY package*.json ./
RUN npm install            # установит зависимости (например, для dev-команд, eslint, vite и т.д.)
COPY vite.config.cjs ./
COPY static/flow/ ./static/flow/
RUN npm run build          # спустится в static/flow, установит фронтенд-зависимости и соберёт SPA
# ───────────────────────────────────────────────────────────────────────────
# 3) Установка Python-зависимостей и подготовка директорий
# 3.1) Копируем requirements.txt и устанавливаем Python-пакеты
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 3.2) Копируем остальной код проекта (Django, настройки, media, статику)
COPY --chown=app:app . .
COPY --chown=app:app important/.env important/.env


# ───────────────────────────────────────────────────────────────────────────
# 4) Переключаемся на пользователя app и открываем порт
USER app
EXPOSE 8000


