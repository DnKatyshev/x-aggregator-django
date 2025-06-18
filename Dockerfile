# 1) Frontend build stage
FROM node:20-alpine AS frontend-builder

WORKDIR /app/static/flow

COPY package.json package-lock.json* ./

COPY static/flow/ .

RUN npm install 

COPY vite.config.js tailwind.config.cjs postcss.config.cjs ./
COPY static/flow/ ./static/flow/

RUN node -e "require('tailwindcss'); console.log('✅ tailwindcss found')"
RUN node -e "require('postcss');     console.log('✅ postcss found')"

RUN npm run build

# 2) Backend / final stage
FROM python:3.13-slim

# Установка Node.js 20 + системных библиотек
RUN apt-get update && apt-get install -y \
    curl \
    gnupg \
    gcc \
    libpq-dev \
  && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
  && apt-get install -y nodejs \
  && rm -rf /var/lib/apt/lists/*

# Create app user and directories
RUN addgroup --system app && adduser --system --ingroup app app
RUN mkdir -p /app /app/var /app/var/logs ./var ./var/logs ./var/redis \
    ./var/redis/data ./var/postgres ./var/logs/celery ./static ./media ./staticfiles \
  && chown -R app:app /app /app/var /app/var/logs \
    ./var ./var/logs ./var/redis ./var/redis/data ./var/postgres \
    ./var/logs/celery ./static ./media ./staticfiles \
  && chmod -R 777 /app /app/var /app/var/logs \
    ./var ./var/logs ./var/redis ./var/redis/data ./var/postgres \
    ./var/logs/celery ./static ./media ./staticfiles

WORKDIR /app

# Копируем готовый фронтенд из первого стейджа
COPY --from=frontend-builder /app/static/flow/dist /app/static/flow/dist

# 4) Установка Python-зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5) Копируем «всё остальное» (код Django, настройки и т.д.)
COPY --chown=app:app . .
COPY --chown=app:app important/.env important/.env

# 6) Меняем пользователя, выставляем порт
USER app
EXPOSE 8000
