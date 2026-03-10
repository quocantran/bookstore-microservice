"""
Django settings for api-gateway project.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-api-gateway-secret-key')

DEBUG = os.environ.get('DEBUG', 'True').lower() in ('true', '1', 'yes')

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'gateway.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'gateway.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True

# Microservice URLs
# ─────────────────────────────────────────────────────────
# Switch mode:
#   Local  (run_all.py)  → USE_DOCKER=false  (default)
#   Docker (docker-compose) → USE_DOCKER=true
# ─────────────────────────────────────────────────────────
_DOCKER = os.environ.get('USE_DOCKER', 'false').lower() in ('true', '1')

def _svc_url(docker_host, local_port):
    """Return Docker internal hostname or localhost URL based on USE_DOCKER."""
    if _DOCKER:
        return os.environ.get(docker_host.upper().replace('-', '_') + '_SERVICE_URL',
                              f'http://{docker_host}:8000')
    return f'http://localhost:{local_port}'

CUSTOMER_SERVICE_URL     = os.environ.get('CUSTOMER_SERVICE_URL',     _svc_url('customer-service',      8001))
STAFF_SERVICE_URL        = os.environ.get('STAFF_SERVICE_URL',        _svc_url('staff-service',         8002))
BOOK_SERVICE_URL         = os.environ.get('BOOK_SERVICE_URL',         _svc_url('book-service',          8004))
CATALOG_SERVICE_URL      = os.environ.get('CATALOG_SERVICE_URL',      _svc_url('catalog-service',       8005))
CART_SERVICE_URL         = os.environ.get('CART_SERVICE_URL',         _svc_url('cart-service',          8006))
ORDER_SERVICE_URL        = os.environ.get('ORDER_SERVICE_URL',        _svc_url('order-service',         8007))
PAY_SERVICE_URL          = os.environ.get('PAY_SERVICE_URL',          _svc_url('pay-service',           8008))
SHIP_SERVICE_URL         = os.environ.get('SHIP_SERVICE_URL',         _svc_url('ship-service',          8009))
COMMENT_RATE_SERVICE_URL = os.environ.get('COMMENT_RATE_SERVICE_URL', _svc_url('comment-rate-service',  8010))
RECOMMENDER_SERVICE_URL  = os.environ.get('RECOMMENDER_SERVICE_URL',  _svc_url('recommender-service',   8011))
