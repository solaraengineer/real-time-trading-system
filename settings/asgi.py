import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'settings.settings')
django.setup()

import asyncio
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from django.core.asgi import get_asgi_application
from logic.routing import websocket_urlpatterns

django_asgi = get_asgi_application()

_binance_task = None


async def application(scope, receive, send):
    global _binance_task
    if _binance_task is None:
        from logic.binance import binance_feed
        _binance_task = asyncio.create_task(binance_feed())

    inner = ProtocolTypeRouter({
        'http': django_asgi,
        'websocket': AuthMiddlewareStack(
            URLRouter(websocket_urlpatterns)
        ),
    })
    await inner(scope, receive, send)
