from django.core.exceptions import ImproperlyConfigured
from .base import *  # noqa: F403,F401

DEBUG = False

if SECRET_KEY == "django-insecure-change-me-in-production":  # noqa: F405
    raise ImproperlyConfigured("SECRET_KEY must be set to a strong value in production.")

if JWT_SECRET in ("SECRET_KEY", "your_super_secret_key_change_this") or len(JWT_SECRET) < 32:  # noqa: F405
    raise ImproperlyConfigured("JWT_SECRET must be at least 32 characters in production.")

# WhiteNoise static file serving
MIDDLEWARE = [  # noqa: F405
    MIDDLEWARE[0],  # corsheaders
    MIDDLEWARE[1],  # SecurityMiddleware
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[2:],
]

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# Persistent DB connections
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)  # noqa: F405
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True  # noqa: F405

# Proxy & HTTPS hardening
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)  # noqa: F405
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000)  # noqa: F405
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"

CSRF_TRUSTED_ORIGINS = [
    u.strip() for u in env("CSRF_TRUSTED_ORIGINS", default=CLIENT_URL).split(",") if u.strip() and u.strip() != "*"  # noqa: F405
]

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[%(asctime)s] %(levelname)s %(name)s: %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": env("LOG_LEVEL", default="INFO"),  # noqa: F405
    },
}
