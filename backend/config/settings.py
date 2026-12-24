import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND = BASE_DIR.parent / "frontend" / "dist"  # the built React app, served by Django

DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-key" if DEBUG else "")
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")

INSTALLED_APPS = ["django.contrib.staticfiles", "rest_framework", "planner"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [FRONTEND]}]
DATABASES = {}  # nothing is stored
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "TIMEOUT": 1200}}
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    # One plan can use hundreds of weather lookups, so protect the free quota.
    "DEFAULT_THROTTLE_RATES": {"plan": "20/min"},
}
STATIC_URL = "static/"
WHITENOISE_ROOT = FRONTEND if FRONTEND.is_dir() else None
USE_TZ = True

OSRM_URL = os.getenv("OSRM_URL", "https://router.project-osrm.org")
PHOTON_URL = os.getenv("PHOTON_URL", "https://photon.komoot.io")
OPEN_METEO_URL = os.getenv("OPEN_METEO_URL", "https://api.open-meteo.com")
MAX_WEATHER_POINTS = 300
