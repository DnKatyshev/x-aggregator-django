FROM python:3.13-slim

# 0. Prep: install Node.js 20 + system deps
RUN apt-get update && apt-get install -y \
      curl gnupg gcc libpq-dev \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# 1. Create app user and dirs
RUN addgroup --system app && adduser --system --ingroup app app
RUN mkdir -p /app /app/var/logs /app/static /app/media /app/staticfiles \
    && chown -R app:app /app /app/var /app/static /app/media /app/staticfiles \
    && chmod -R 777 /app /app/var /app/static /app/media /app/staticfiles

WORKDIR /app

# 2. Frontend: copy package.json + vite config, install deps
COPY package*.json vite.config.cjs ./
RUN npm install

# 3. Frontend: copy source and build
COPY static/flow/ ./static/flow/
RUN npm run build
# → build output now in /app/static/flow/dist

# 4. Python deps
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy Django code & env
COPY --chown=app:app . .
COPY --chown=app:app important/.env important/.env

# 6. Switch to unprivileged user
USER app

EXPOSE 8000
