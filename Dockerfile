FROM python:3.13-slim-bookworm

# Установка Node.js 20 + системных библиотек
RUN apt-get update && apt-get install -y \
    curl \
    gnupg \
    gcc \
    libpq-dev \
  && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
  && apt-get install -y nodejs \
  && rm -rf /var/lib/apt/lists/*

RUN addgroup --system app && adduser --system --ingroup app app

# Создаём папки и даём 777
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
