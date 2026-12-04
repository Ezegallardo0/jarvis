"""Health metrics and circuit-breaker state for AI providers."""
from dataclasses import dataclass, field
from datetime import datetime
import threading
import time


_COOLDOWN_BASE_SECONDS = 30
_COOLDOWN_MAX_SECONDS = 600


@dataclass
class _ProviderState:
    status: str = "sin_verificar"
    requests: int = 0
    errors: int = 0
    consecutive_errors: int = 0
    average_latency_ms: float | None = None
    last_latency_ms: int | None = None
    last_used: str = ""
    last_error: str = ""
    cooldown_until: float = 0
    probe_in_progress: bool = False


_STATES = {}
_LOCK = threading.Lock()


def puede_intentar(proveedor):
    """Reserve a single half-open probe when a provider's cooldown expires."""
    with _LOCK:
        estado = _STATES.setdefault(proveedor, _ProviderState())
        ahora = time.monotonic()
        if estado.cooldown_until > ahora:
            return False
        if estado.cooldown_until and estado.probe_in_progress:
            return False
        if estado.cooldown_until:
            estado.probe_in_progress = True
            estado.status = "comprobando"
        return True


def registrar_exito(proveedor, latencia_ms):
    with _LOCK:
        estado = _STATES.setdefault(proveedor, _ProviderState())
        estado.requests += 1
        estado.consecutive_errors = 0
        estado.cooldown_until = 0
        estado.probe_in_progress = False
        estado.status = "conectado"
        estado.last_latency_ms = max(0, round(latencia_ms))
        estado.average_latency_ms = (
            float(estado.last_latency_ms)
            if estado.average_latency_ms is None
            else estado.average_latency_ms * 0.8 + estado.last_latency_ms * 0.2
        )
        estado.last_used = datetime.now().astimezone().isoformat(timespec="seconds")
        estado.last_error = ""


def registrar_error(proveedor, detalle, status_code=None):
    with _LOCK:
        estado = _STATES.setdefault(proveedor, _ProviderState())
        estado.errors += 1
        estado.consecutive_errors += 1
        estado.probe_in_progress = False
        estado.last_used = datetime.now().astimezone().isoformat(timespec="seconds")
        estado.last_error = str(detalle or "Error interno")[:300]
        multiplicador = 2 ** min(estado.consecutive_errors - 1, 5)
        cooldown = min(
            _COOLDOWN_MAX_SECONDS,
            _COOLDOWN_BASE_SECONDS * multiplicador,
        )
        if status_code == 429:
            cooldown = max(cooldown, 60)
        elif status_code in {400, 401, 403, 404}:
            cooldown = max(cooldown, 300)
        estado.cooldown_until = time.monotonic() + cooldown
        estado.status = "cooldown"


def estado_proveedor(proveedor):
    with _LOCK:
        estado = _STATES.get(proveedor)
        if estado is None:
            return {
                "status": "sin_verificar",
                "requests": 0,
                "errors": 0,
                "average_latency_ms": None,
                "last_latency_ms": None,
                "last_used": "",
                "last_error": "",
                "cooldown_seconds": 0,
            }
        restante = max(0, round(estado.cooldown_until - time.monotonic()))
        return {
            "status": estado.status,
            "requests": estado.requests,
            "errors": estado.errors,
            "average_latency_ms": (
                round(estado.average_latency_ms)
                if estado.average_latency_ms is not None
                else None
            ),
            "last_latency_ms": estado.last_latency_ms,
            "last_used": estado.last_used,
            "last_error": estado.last_error,
            "cooldown_seconds": restante,
        }


def estados_proveedores(proveedores):
    return {proveedor: estado_proveedor(proveedor) for proveedor in proveedores}


def reiniciar_estados():
    """Reset process-local state for tests."""
    with _LOCK:
        _STATES.clear()
