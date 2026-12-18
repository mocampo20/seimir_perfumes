import socket

import pytest

from scentpilot import ia, personal, usuario

_LOCALES = {"127.0.0.1", "localhost", "::1", "0.0.0.0", ""}


@pytest.fixture(autouse=True)
def _personal_temporal(tmp_path, monkeypatch):
    """Ninguna prueba escribe en data/user: el estado personal siempre va a una carpeta temporal."""
    monkeypatch.setattr(personal, "USER", tmp_path / "personal_user")
    monkeypatch.setattr(usuario, "USER", tmp_path / "personal_user")


@pytest.fixture(autouse=True)
def _sin_ia_real(monkeypatch, tmp_path):
    """Salvaguarda global: ninguna prueba puede contactar a Anthropic, aunque exista una clave en el entorno.

    1. El entorno parte limpio (sin clave, modo ni modelo) y `.env` apunta a un archivo inexistente.
    2. `ia._crear_cliente` falla de inmediato salvo que la prueba lo sustituya por un cliente falso.
    3. Cualquier conexión de red a un host no local falla (cubre también el SDK real, si está instalado).
    """
    for v in ia.ENV_PERMITIDAS:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(ia, "ENV_FILE", tmp_path / "sin_env" / ".env")

    def _bloqueado(*a, **k):
        raise AssertionError("Las pruebas no pueden crear un cliente real de Anthropic: usa un proveedor o cliente falso.")

    _bloqueado.original = ia._crear_cliente          # solo para probar el mensaje de «SDK ausente»; nunca se invoca con red
    monkeypatch.setattr(ia, "_crear_cliente", _bloqueado)

    def _host(direccion):
        return direccion[0] if isinstance(direccion, tuple) and direccion else None

    conectar_orig = socket.socket.connect

    def _connect(self, direccion, *a, **k):
        if self.family == getattr(socket, "AF_UNIX", None) or _host(direccion) in _LOCALES:
            return conectar_orig(self, direccion, *a, **k)
        raise AssertionError(f"Red bloqueada en pruebas: conexión a {_host(direccion)!r} no permitida.")

    def _resolver(host, *a, **k):
        if host in _LOCALES:
            return resolver_orig(host, *a, **k)
        raise AssertionError(f"Red bloqueada en pruebas: resolución de {host!r} no permitida.")

    resolver_orig = socket.getaddrinfo
    monkeypatch.setattr(socket.socket, "connect", _connect)
    monkeypatch.setattr(socket, "getaddrinfo", _resolver)
