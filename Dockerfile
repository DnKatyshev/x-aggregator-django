# 1) Frontend build stage
FROM node:18-alpine AS frontend-builder

# Set working dir to the frontend source
WORKDIR /app/static/flow

# Copy package.json from root into this directory
COPY package.json package-lock.json* ./

# Copy frontend source code
COPY static/flow/ .

# Install dependencies and build
RUN npm install && npm run build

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

# 1) Фронтенд: копируем package.json и устанавливаем Node-зависимости
COPY package*.json ./
RUN npm install

# 2) Копируем vite.config.cjs и исходники фронтенда
COPY vite.config.cjs ./
COPY static/flow/ ./static/flow/

# 3) Собираем фронтенд
RUN npm run build
# → после этого в /app/static/flow/dist окажутся все сборки

# 4) Установка Python-зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5) Копируем «всё остальное» (код Django, настройки и т.д.)
COPY --chown=app:app . .
COPY --chown=app:app important/.env important/.env

# 6) Меняем пользователя, выставляем порт
USER app
EXPOSE 8000
