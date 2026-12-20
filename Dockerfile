# Минимальный образ для локального запуска сервиса:
#   docker build -t ahp-service .
#   docker run --rm -p 8000:8000 ahp-service
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    DATABASE_URL=sqlite:////data/ahp.db

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY alembic.ini ./
COPY migrations ./migrations
RUN pip install --no-cache-dir --quiet .

VOLUME ["/data"]
EXPOSE 8000
CMD ["python", "-m", "ahp_service", "--host", "0.0.0.0", "--port", "8000", "--database-url", "sqlite:////data/ahp.db"]
