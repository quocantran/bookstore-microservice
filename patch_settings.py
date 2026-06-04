"""
gen_dockerfiles.py - Generate standardized Dockerfiles for all Django services.
Uses Waitress (production WSGI) instead of runserver.
"""
import os

BASE = os.path.dirname(os.path.abspath(__file__))

SERVICES = {
    'api-gateway':        'gateway.wsgi:application',
    'customer-service':   'customer_service.wsgi:application',
    'staff-service':      'staff_service.wsgi:application',
    'product-service':    'product_service.wsgi:application',
    'catalog-service':    'catalog_service.wsgi:application',
    'cart-service':       'cart_service.wsgi:application',
    'order-service':      'order_service.wsgi:application',
    'pay-service':        'pay_service.wsgi:application',
    'ship-service':       'ship_service.wsgi:application',
    'comment-rate-service': 'comment_rate_service.wsgi:application',
    'recommender-service':  'recommender_service.wsgi:application',
}

DOCKERFILE_TEMPLATE = """\
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# MySQL client libraries required for mysqlclient
RUN apt-get update && apt-get install -y \\
    default-libmysqlclient-dev \\
    build-essential \\
    pkg-config \\
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# Migrate then serve with Waitress (multi-threaded production WSGI)
CMD ["sh", "-c", "python manage.py migrate --no-input && waitress-serve --listen=0.0.0.0:8000 --threads=8 {wsgi_module}"]
"""

for service, wsgi in SERVICES.items():
    path = os.path.join(BASE, service, 'Dockerfile')
    content = DOCKERFILE_TEMPLATE.format(wsgi_module=wsgi)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)
    print(f"[OK] {service}/Dockerfile  ->  {wsgi}")

print(f"\nGenerated {len(SERVICES)} Dockerfiles.")
