# 1) Базовый образ Python + установка Node.js для сборки фронтенда
FROM python:3.13-slim-bookworm AS build-base

# Устанавливаем системные зависимости: gcc, libpq-dev (для Python) и curl, gnupg (для Node.js)
RUN apt-get update && apt-get install -y \
      curl \
      gnupg \
      gcc \
      libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Устанавливаем Node.js 18 из NodeSource
RUN curl -fsSL https://deb.nodesource.com/setup_18.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Создаём пользователя 'app'
RUN addgroup --system app && adduser --system --ingroup app app

WORKDIR /app

# ───────────────────────────────────────────────────────────────────────────
# 2) Сборка фронтенда
#
# Предполагается, что package.json и package-lock.json лежат в корне /app,
# а исходники фронтенда находятся в /app/static/flow.

# 2.1) Копируем package.json и lock-файлы из корня
COPY package*.json ./

# 2.2) Устанавливаем npm-зависимости
RUN npm install

# Копируем Vite-конфиг, чтобы он был доступен
COPY vite.config.cjs ./

# 2.3) Копируем весь код фронтенда из static/flow
COPY static/flow/ ./static/flow/

# 2.4) Переходим в папку со сборкой фронтенда и собираем
WORKDIR /app/static/flow
RUN npm run build

# ───────────────────────────────────────────────────────────────────────────
# 3) Перемещаем результат сборки фронтенда в папку, откуда Django будет его собирать
#
# React/Vue/Angular-бандл после `npm run build` лежит в /app/static/flow/build.
# Скопируем его в /app/static/flow_build для collectstatic.
RUN mkdir -p /app/static/flow_build \
    && cp -R /app/static/flow/dist/* /app/static/flow_build/

# ───────────────────────────────────────────────────────────────────────────
# 4) Сборка backend (Django)
WORKDIR /app

# 4.1) Копируем requirements.txt и устанавливаем Python-зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4.2) Копируем весь остальной код проекта (backend, настройки, media, статические директории)
COPY --chown=app:app . .
COPY --chown=app:app ./important/.env /app/important/.env

# 4.3) Создаём необходимые директории и выставляем права
RUN mkdir -p /app/var /app/var/logs /app/var/redis /app/var/redis/data \
        /app/var/postgres /app/var/logs/celery /app/media /app/staticfiles \
    && chown -R app:app /app \
    && chmod -R 777 /app

# Переключаемся на пользователя app
USER app

EXPOSE 8000

# ───────────────────────────────────────────────────────────────────────────
# 5) В переменной CMD: collectstatic (соберёт Django-статику + фронтенд/flow_build),
#    затем migrate, затем uvicorn.
CMD bash -c "\
    python manage.py collectstatic --noinput \
    && python manage.py migrate \
    && uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --workers 3 \
"
