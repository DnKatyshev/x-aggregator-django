FROM python:3.13-slim

# Установка системных библиотек для Django/PostgreSQL
RUN apt-get update && apt-get install -y \
    curl \
    gnupg \
    gcc \
    libpq-dev \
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

# Установка Python-зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код Django
COPY --chown=app:app . .
COPY --chown=app:app important/.env important/.env

USER app
EXPOSE 8000