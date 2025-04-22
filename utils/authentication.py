from rest_framework.authentication import BaseAuthentication
from rest_framework import exceptions
from django.conf import settings


class APIKeyAuthentication(BaseAuthentication):
    """
    Ищем API‑ключ в заголовках X-API-KEY или Authorization: Bearer <ключ>
    """

    def authenticate(self, request):
        header = request.headers.get("X-API-KEY") or request.headers.get(
            "Authorization"
        )
        if not header:
            raise exceptions.AuthenticationFailed("API-ключ не передан")
        # если передано в формате "Bearer <ключ>"
        if header.startswith("Bearer "):
            api_key = header.split(" ", 1)[1]
        else:
            api_key = header
        if api_key != settings.API_KEY:
            raise exceptions.AuthenticationFailed("Неверный API-ключ")
        # не привязываем к пользователю, просто помечаем запрос как аутентифицированный
        return (None, None)
