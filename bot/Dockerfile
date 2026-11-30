
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

COPY bot/requirements.txt ./bot/requirements.txt

RUN pip install --no-cache-dir -r bot/requirements.txt

COPY bot ./bot

CMD ["python", "-m", "bot.main"]
