FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist
ENV DJANGO_DEBUG=0 PYTHONUNBUFFERED=1
# One process with threads, so every request shares the in-memory cache.
CMD ["sh", "-c", "gunicorn config.wsgi --workers 1 --threads 8 --timeout 90 --bind 0.0.0.0:${PORT:-8000}"]
