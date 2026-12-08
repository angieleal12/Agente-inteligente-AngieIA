"""Configuración del limitador de peticiones por IP para proteger las rutas de la API."""

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address


def obtener_ip_cliente(request: Request) -> str:
    """Obtiene la IP real del cliente priorizando el encabezado confiable de Fly.io."""
    ip_fly = request.headers.get("Fly-Client-IP")
    if ip_fly and ip_fly.strip():
        return ip_fly.strip()

    return get_remote_address(request) or "127.0.0.1"


limitador = Limiter(key_func=obtener_ip_cliente)