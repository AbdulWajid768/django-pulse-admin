from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = "demo-only-not-secret"
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
ROOT_URLCONF = "demo.urls"
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

INSTALLED_APPS = [
    "pulse_admin",  # must come before the admin
    "pulse_admin.apps.PulseAdminConfig",  # replaces "django.contrib.admin"
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "shop",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
STATIC_URL = "static/"

PULSE_ADMIN = {
    "SITE_HEADER": "Acme Commerce",
    "SITE_TITLE": "Acme admin",
    "ENVIRONMENT": ("Staging", "warning"),
    "KPI_MODELS": ["shop.order", "shop.customer", "shop.product", "shop.ticket"],
    # Aim for 300 new orders and 60 new customers every 30 days.
    "KPI_TARGETS": {"shop.order": 300, "shop.customer": 60},
    "MODEL_ICONS": {"shop.ticket": "message"},
    "SIDEBAR": {
        "order": ["shop", "shop.order", "shop.ticket"],
        "links": [
            {
                "title": "Pulse Admin docs",
                "url": "https://github.com/AbdulWajid768/django-pulse-admin",
                "new_tab": True,
            },
            {
                "title": "Pending orders",
                "url": "/admin/shop/order/?status__exact=pending",
                "icon": "cart",
                "permission": "shop.view_order",
            },
        ],
    },
    "MODEL_BADGES": {"shop.order": "shop.admin.pending_orders"},
}

LANGUAGES = [("en", "English"), ("fr", "French"), ("de", "German")]
