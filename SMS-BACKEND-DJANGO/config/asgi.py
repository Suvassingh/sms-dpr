import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django_asgi_app = get_asgi_application()

from apps.communication.ws import chat_websocket_app  # noqa: E402


async def application(scope, receive, send):
    if scope["type"] == "http":
        await django_asgi_app(scope, receive, send)
    elif scope["type"] == "websocket":
        path = scope.get("path", "")
        if path.rstrip("/") == "/ws/chat":
            await chat_websocket_app(scope, receive, send)
        else:
            await send({"type": "websocket.close", "code": 4004})
    else:
        raise NotImplementedError(f"Unknown ASGI scope type {scope['type']}")
