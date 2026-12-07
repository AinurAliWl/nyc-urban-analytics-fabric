FROM python:3.12-slim-bookworm

WORKDIR /app
RUN pip install --no-cache-dir "psycopg[binary]==3.2.9" "tzdata==2025.2"
COPY sync_weather.py .
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "sync_weather.py"]
