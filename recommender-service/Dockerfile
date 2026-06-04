FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# MySQL client libraries + build tools for native extensions
RUN apt-get update && apt-get install -y \
    default-libmysqlclient-dev \
    build-essential \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY . .

# Create directory for AI model artifacts
RUN mkdir -p /app/ai_models

EXPOSE 8000

# Migrate then serve with Waitress (multi-threaded production WSGI)
CMD ["sh", "-c", "python manage.py migrate --no-input --skip-checks && waitress-serve --listen=0.0.0.0:8000 --threads=8 recommender_service.wsgi:application"]
