"""
Django settings for api-gateway project.
Pure REST API Gateway with JWT authentication.
"""

import os
from pathlib import Path
from datetime import timedelta

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-api-gateway-secret-key')
JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'ecommerce-jwt-super-secret-key-2024')
JWT_ACCESS_TOKEN_LIFETIME = timedelta(hours=24)
JWT_REFRESH_TOKEN_LIFETIME = timedelta(days=7)

DEBUG = False

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'rest_framework',
    'app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'gateway.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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
        'CONN_MAX_AGE': 60,
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True
CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
]

REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
}

# Microservice URLs
_DOCKER = os.environ.get('USE_DOCKER', 'false').lower() in ('true', '1')

def _svc_url(docker_host, local_port):
    if _DOCKER:
        return os.environ.get(docker_host.upper().replace('-', '_') + '_SERVICE_URL',
                              f'http://{docker_host}:8000')
    return f'http://127.0.0.1:{local_port}'

CUSTOMER_SERVICE_URL     = os.environ.get('CUSTOMER_SERVICE_URL',     _svc_url('customer-service',      8001))
STAFF_SERVICE_URL        = os.environ.get('STAFF_SERVICE_URL',        _svc_url('staff-service',         8002))
PRODUCT_SERVICE_URL      = os.environ.get('PRODUCT_SERVICE_URL',      _svc_url('product-service',       8004))
CART_SERVICE_URL         = os.environ.get('CART_SERVICE_URL',         _svc_url('cart-service',          8006))
ORDER_SERVICE_URL        = os.environ.get('ORDER_SERVICE_URL',        _svc_url('order-service',         8007))
PAY_SERVICE_URL          = os.environ.get('PAY_SERVICE_URL',          _svc_url('pay-service',           8008))
SHIP_SERVICE_URL         = os.environ.get('SHIP_SERVICE_URL',         _svc_url('ship-service',          8009))
COMMENT_RATE_SERVICE_URL = os.environ.get('COMMENT_RATE_SERVICE_URL', _svc_url('comment-rate-service',  8010))
RECOMMENDER_SERVICE_URL  = os.environ.get('RECOMMENDER_SERVICE_URL',  _svc_url('recommender-service',   8011))
