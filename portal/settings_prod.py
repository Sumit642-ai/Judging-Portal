from .settings import *
import os
import dj_database_url

# Production overrides — read sensitive values from environment
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', SECRET_KEY)
DEBUG = os.environ.get('DJANGO_DEBUG', 'False').lower() in ('true', '1')

ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', '127.0.0.1').split(',')

# Database from DATABASE_URL (e.g. postgres://user:pass@host:port/dbname)
DATABASES = {
    'default': dj_database_url.config(default=f'sqlite:///{os.path.join(BASE_DIR, "db.sqlite3")}')
}

# Static files
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

# Security
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SECURE = True
