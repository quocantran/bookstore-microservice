"""
Django settings for order_service project.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-order-service-secret-key')

DEBUG = False

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'drf_yasg',
    'app',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'order_service.urls'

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

WSGI_APPLICATION = 'order_service.wsgi.application'

# PostgreSQL — use PG_* env vars locally; Docker compose overrides DB_HOST/DB_PORT directly
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('DB_NAME', 'bookstore_order'),
        'USER': os.environ.get('DB_USER', os.environ.get('PG_USER', 'postgres')),
        'PASSWORD': os.environ.get('DB_PASSWORD', os.environ.get('PG_PASSWORD', 'bookstore2024')),
        'HOST': os.environ.get('DB_HOST', os.environ.get('PG_HOST', '127.0.0.1')),
        'PORT': os.environ.get('DB_PORT', os.environ.get('PG_PORT', '5432')),
        'CONN_MAX_AGE': 60,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = False

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True

REST_FRAMEWORK = {
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.AllowAny'],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 10,
}

SWAGGER_SETTINGS = {
    'SECURITY_DEFINITIONS': {
        'Bearer': {'type': 'apiKey', 'name': 'Authorization', 'in': 'header'}
    }
}

_DOCKER = os.environ.get('USE_DOCKER', 'false').lower() in ('true', '1')

def _svc_url(docker_host, local_port):
    if _DOCKER:
        return f'http://{docker_host}:8000'
    return f'http://127.0.0.1:{local_port}'

CART_SERVICE_URL = os.environ.get('CART_SERVICE_URL', _svc_url('cart-service', 8006))
PAY_SERVICE_URL = os.environ.get('PAY_SERVICE_URL', _svc_url('pay-service', 8008))
SHIP_SERVICE_URL = os.environ.get('SHIP_SERVICE_URL', _svc_url('ship-service', 8009))
PRODUCT_SERVICE_URL = os.environ.get('PRODUCT_SERVICE_URL', _svc_url('product-service', 8004))
RECOMMENDER_SERVICE_URL = os.environ.get('RECOMMENDER_SERVICE_URL', _svc_url('recommender-service', 8011))
