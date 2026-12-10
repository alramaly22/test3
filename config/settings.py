"""Django settings. All secrets come from environment variables (see .env.example)."""
import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv():
    """Tiny .env loader for local development (Vercel injects real env vars)."""
    f = BASE_DIR / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def env_list(name):
    return [x.strip() for x in os.environ.get(name, "").split(",") if x.strip()]


DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-only-insecure-key"
    else:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY is required when DJANGO_DEBUG != 1")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS") or (["localhost", "127.0.0.1", "testserver"] if DEBUG else [])
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "payments",
    "analytics",
]

MIDDLEWARE = [
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "payments.seo.RobotsHeaderMiddleware",
    "analytics.middleware.VisitTrackingMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

# ---- Database: PostgreSQL (Neon) in production, SQLite only for local DEBUG/tests ----
_db_url = os.environ.get("DATABASE_URL", "")
if _db_url:
    DATABASES = {"default": dj_database_url.parse(_db_url, conn_max_age=0, ssl_require=not DEBUG)}
elif DEBUG:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
else:
    raise ImproperlyConfigured("DATABASE_URL is required in production (PostgreSQL / Neon)")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en"
TIME_ZONE = "Africa/Cairo"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- Static files ----
# Django admin assets: /static/ (served through WhiteNoise finders, no collectstatic step needed on Vercel).
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
WHITENOISE_USE_FINDERS = True
# The website's own css/ js/ image/ are served from the site root (/css/.., /js/.., /image/..)
# so the existing relative links keep working. HTML pages are NOT in this folder on purpose:
# they are served by Django views so form.html can be gated behind a verified payment.
WHITENOISE_ROOT = BASE_DIR / "public"

# ---- Security ----
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "1") == "1"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")

# ---- Fawaterk ----
FAWATERK = {
    "CLIENT_ID": os.environ.get("FAWATERK_CLIENT_ID", ""),
    "CLIENT_SECRET": os.environ.get("FAWATERK_CLIENT_SECRET", ""),
    "API_KEY": os.environ.get("FAWATERK_API_KEY", ""),          # vendor hash key -> webhook HMAC
    "PROVIDER_KEY": os.environ.get("FAWATERK_PROVIDER_KEY", ""),  # only needed for iframe/plugin flows
    "TOKEN_URL": os.environ.get("FAWATERK_TOKEN_URL", "https://app.fawaterk.com/oauth/token"),
    "BASE_URL": os.environ.get("FAWATERK_BASE_URL", "https://app.fawaterk.com").rstrip("/"),
    "TIMEOUT": 15,
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"payments": {"handlers": ["console"], "level": "INFO"}},
}

# ---- Caching of static files (css/js urls carry ?v=<hash>, see payments/seo.py) ----
WHITENOISE_MAX_AGE = 86400


def _whitenoise_headers(headers, path, url):
    if url.lower().endswith((".webp", ".jpg", ".jpeg", ".png", ".svg", ".woff2", ".ico")):
        headers["Cache-Control"] = "public, max-age=2592000"
    elif "/vendor/" in url:
        headers["Cache-Control"] = "public, max-age=31536000, immutable"


WHITENOISE_ADD_HEADERS_FUNCTION = _whitenoise_headers
