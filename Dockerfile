FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/data/trivia.db \
    CONFIG_FILE=/app/config/config.yaml

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot ./bot
COPY database ./database
COPY config/config.example.yaml ./config/config.example.yaml

RUN mkdir -p /data
CMD ["python", "-m", "bot.main"]
