import os, secrets
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PRIVATE = BASE / ".private"
PRIVATE.mkdir(mode=0o700, exist_ok=True)
key = PRIVATE / "key"
if not os.getenv("LODGE_SECRET_KEY") and not key.exists():
    key.write_text(secrets.token_urlsafe(64))
SECRET_KEY = os.getenv("LODGE_SECRET_KEY") or key.read_text()
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"] + os.getenv(
    "LODGE_HOST", ""
).split(",")
CSRF_TRUSTED_ORIGINS = ["https://" + h for h in ALLOWED_HOSTS if h]
INSTALLED_APPS = [
    "django.contrib." + x
    for x in ["admin", "auth", "contenttypes", "sessions", "messages", "staticfiles"]
] + ["desk"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "desk.service.Service",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "desk.urls"
DATABASES = {
    "default": dict(
        ENGINE="django.db.backends.sqlite3",
        NAME=PRIVATE / "lodge.sqlite3",
        OPTIONS={"transaction_mode": "IMMEDIATE", "timeout": 10},
    )
}
TEMPLATES = [
    dict(
        BACKEND="django.template.backends.django.DjangoTemplates",
        APP_DIRS=True,
        DIRS=[BASE / "desk" / "templates"],
        OPTIONS={
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "desk.views.context",
            ]
        },
    )
]
TIME_ZONE = "Africa/Lusaka"
USE_TZ = True
STATIC_URL = "/static/"
MEDIA_ROOT = PRIVATE / "photos"
MEDIA_URL = "/photos/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "/auth.html"
LOGIN_REDIRECT_URL = "/dashboard/"
LOGOUT_REDIRECT_URL = "/"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + x + "Validator"}
    for x in [
        "MinimumLength",
        "CommonPassword",
        "NumericPassword",
        "UserAttributeSimilarity",
    ]
]
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = PRIVATE / "mail"
SESSION_COOKIE_AGE = 28800
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = bool(os.getenv("LODGE_HOST"))

HOLD_MINUTES = max(1, int(os.getenv("HOLD_MINUTES", "30")))
LOGIN_LIMIT = int(os.getenv("LOGIN_LIMIT", "15"))
DATABASES["default"]["TEST"] = {"NAME": PRIVATE / "test.sqlite3"}
