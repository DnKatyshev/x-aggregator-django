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

# System dependencies
RUN apt-get update \
    && apt-get install -y curl gnupg gcc libpq-dev \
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

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy Django code and environment
COPY --chown=app:app . .
COPY --chown=app:app important/.env important/.env

# Copy built frontend assets into Django staticfiles dir
COPY --from=frontend-builder /app/static/flow/dist /app/staticfiles

USER app
EXPOSE 8000
