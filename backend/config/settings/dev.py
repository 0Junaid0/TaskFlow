import os

from .base import *  # noqa: F401, F403
from .base import INSTALLED_APPS

DEBUG = True

# Daphne overrides `runserver` with an ASGI server (needed for Channels/WebSockets in dev).
# It is intentionally not loaded in base/test settings: production runs the `daphne`
# command directly, and tests do not need the runserver override.
INSTALLED_APPS = ["daphne", *INSTALLED_APPS]

# Optional fallback for running locally without Redis.
if os.environ.get("USE_INMEMORY_SERVICES", "False").lower() in ("true", "1"):
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
