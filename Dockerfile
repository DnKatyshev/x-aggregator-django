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

COPY package*.json vite.config.cjs ./
RUN npm install

# 3. Frontend: copy source and build
COPY static/flow/ ./static/flow/
RUN npm run build
# → build output now in /app/static/flow/dist

RUN cp -r ./static/flow/dist /dist-build

# 4) Установка Python-зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5) Копируем «всё остальное» (код Django, настройки и т.д.)
COPY --chown=app:app . .
COPY --chown=app:app important/.env important/.env

# 6) Меняем пользователя, выставляем порт
USER app
EXPOSE 8000
