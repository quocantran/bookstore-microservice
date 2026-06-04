FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# MySQL client libraries required for mysqlclient
RUN apt-get update && apt-get install -y \
    default-libmysqlclient-dev \
    build-essential \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Migrate then serve with Waitress (multi-threaded production WSGI)
CMD ["sh", "-c", "python manage.py migrate --no-input --skip-checks && waitress-serve --listen=0.0.0.0:8000 --threads=8 comment_rate_service.wsgi:application"]
