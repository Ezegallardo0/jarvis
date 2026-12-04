"""Administración bajo demanda de modelos del servidor Ollama configurado."""
from __future__ import annotations

import re
import threading
import uuid
from typing import Any

import config

_MODELO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")


def _valor(objeto: Any, nombre: str, predeterminado: Any = None) -> Any:
    if isinstance(objeto, dict):
        return objeto.get(nombre, predeterminado)
    return getattr(objeto, nombre, predeterminado)


def _texto_modelo(modelo: Any) -> str:
    nombre = _valor(modelo, "model") or _valor(modelo, "name")
    if not isinstance(nombre, str) or not nombre.strip():
        raise ValueError("Ollama devolvió un modelo sin nombre.")
    return nombre.strip()


def validar_nombre_modelo(nombre: str) -> str:
    nombre = str(nombre or "").strip()
    if not _MODELO_RE.fullmatch(nombre) or ".." in nombre:
        raise ValueError("El nombre del modelo de Ollama no tiene un formato válido.")
    return nombre


class OllamaManager:
    """Gestiona el ciclo de vida de modelos sin mantenerlos cargados en Jarvis."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._client = None
        self._client_host = ""
        self._jobs: dict[str, dict[str, Any]] = {}
        self._pull_activo: str | None = None

    def _cliente(self):
        host = str(config.OLLAMA_HOST).strip()
        with self._lock:
            if self._client is None or self._client_host != host:
                try:
                    import ollama
                except ImportError as error:
                    raise RuntimeError(
                        "El cliente Python de Ollama no está instalado en el entorno de Jarvis."
                    ) from error
                self._client = ollama.Client(host=host, timeout=5.0)
                self._client_host = host
            return self._client

    @staticmethod
    def _resumir_modelo(modelo: Any, en_ejecucion: dict[str, Any]) -> dict[str, Any]:
        nombre = _texto_modelo(modelo)
        detalles = _valor(modelo, "details", {}) or {}
        activo = en_ejecucion.get(nombre, {})
        return {
            "name": nombre,
            "size": _valor(modelo, "size", 0) or 0,
            "digest": _valor(modelo, "digest", "") or "",
            "modified_at": str(_valor(modelo, "modified_at", "") or ""),
            "family": _valor(detalles, "family", "") or "",
            "parameter_size": _valor(detalles, "parameter_size", "") or "",
            "quantization": _valor(detalles, "quantization_level", "") or "",
            "format": _valor(detalles, "format", "") or "",
            "running": nombre in en_ejecucion,
            "size_vram": _valor(activo, "size_vram", 0) or 0,
            "expires_at": str(_valor(activo, "expires_at", "") or ""),
        }

    def listar_modelos(self) -> list[dict[str, Any]]:
        respuesta = self._cliente().list()
        modelos = _valor(respuesta, "models", [])
        if not isinstance(modelos, (list, tuple)):
            raise RuntimeError("Ollama devolvió una lista de modelos inválida.")
        activos_respuesta = self._cliente().ps()
        activos = _valor(activos_respuesta, "models", [])
        en_ejecucion = {
            _texto_modelo(modelo): modelo
            for modelo in (activos if isinstance(activos, (list, tuple)) else [])
        }
        return [
            self._resumir_modelo(modelo, en_ejecucion)
            for modelo in modelos
        ]

    def estado(self) -> dict[str, Any]:
        try:
            modelos = self.listar_modelos()
        except Exception as error:
            return {
                "available": False,
                "host": config.OLLAMA_HOST,
                "selected_model": config.MODELO,
                "models": [],
                "error": f"{type(error).__name__}: {error}",
                "pulls": self.listar_descargas(),
            }
        return {
            "available": True,
            "host": config.OLLAMA_HOST,
            "selected_model": config.MODELO,
            "models": modelos,
            "error": "",
            "pulls": self.listar_descargas(),
        }

    def obtener_modelo(self, nombre: str) -> dict[str, Any]:
        nombre = validar_nombre_modelo(nombre)
        if not any(modelo["name"] == nombre for modelo in self.listar_modelos()):
            raise ValueError(f"El modelo «{nombre}» no está instalado en Ollama.")
        respuesta = self._cliente().show(nombre)
        detalles = _valor(respuesta, "details", {}) or {}
        capacidades = _valor(respuesta, "capabilities", []) or []
        return {
            "name": nombre,
            "family": _valor(detalles, "family", "") or "",
            "parameter_size": _valor(detalles, "parameter_size", "") or "",
            "quantization": _valor(detalles, "quantization_level", "") or "",
            "format": _valor(detalles, "format", "") or "",
            "capabilities": list(capacidades) if isinstance(capacidades, (list, tuple)) else [],
        }

    def iniciar_descarga(self, nombre: str) -> dict[str, Any]:
        nombre = validar_nombre_modelo(nombre)
        with self._lock:
            if self._pull_activo is not None:
                actual = self._jobs[self._pull_activo]
                raise RuntimeError(
                    f"Ya hay una descarga en curso para «{actual['model']}»."
                )
            job_id = uuid.uuid4().hex
            job = {
                "id": job_id,
                "model": nombre,
                "status": "queued",
                "completed": 0,
                "total": 0,
                "error": "",
            }
            self._jobs[job_id] = job
            self._pull_activo = job_id
            hilo = threading.Thread(
                target=self._descargar,
                args=(job_id, nombre),
                name=f"Jarvis-Ollama-pull-{job_id[:8]}",
                daemon=True,
            )
            hilo.start()
            return dict(job)

    def _descargar(self, job_id: str, nombre: str) -> None:
        try:
            with self._lock:
                self._jobs[job_id]["status"] = "downloading"
            for avance in self._cliente().pull(nombre, stream=True):
                with self._lock:
                    job = self._jobs[job_id]
                    job["status"] = str(_valor(avance, "status", "downloading"))
                    job["completed"] = _valor(avance, "completed", 0) or 0
                    job["total"] = _valor(avance, "total", 0) or 0
                    job["digest"] = _valor(avance, "digest", "") or ""
            with self._lock:
                self._jobs[job_id]["status"] = "completed"
        except Exception as error:
            with self._lock:
                self._jobs[job_id]["status"] = "error"
                self._jobs[job_id]["error"] = f"{type(error).__name__}: {error}"
        finally:
            with self._lock:
                if self._pull_activo == job_id:
                    self._pull_activo = None

    def listar_descargas(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(job) for job in self._jobs.values()]

    def obtener_descarga(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(str(job_id))
            return dict(job) if job else None

    def descargar_de_memoria(self, nombre: str) -> dict[str, Any]:
        nombre = validar_nombre_modelo(nombre)
        if not any(
            modelo["name"] == nombre and modelo["running"]
            for modelo in self.listar_modelos()
        ):
            raise ValueError(f"El modelo «{nombre}» no está cargado en memoria.")
        self._cliente().generate(model=nombre, prompt="", keep_alive=0)
        return {"model": nombre, "unloaded": True}

    def eliminar_modelo(self, nombre: str) -> dict[str, Any]:
        nombre = validar_nombre_modelo(nombre)
        if nombre in {config.MODELO, config.MODELO_VISION}:
            raise ValueError(
                "No se puede eliminar el modelo conversacional o visual seleccionado. "
                "Seleccioná otro modelo primero."
            )
        instalados = self.listar_modelos()
        modelo = next((item for item in instalados if item["name"] == nombre), None)
        if modelo is None:
            raise ValueError(f"El modelo «{nombre}» no está instalado en Ollama.")
        if modelo["running"]:
            raise ValueError(
                f"El modelo «{nombre}» está en memoria. Liberalo antes de eliminarlo."
            )
        respuesta = self._cliente().delete(nombre)
        return {
            "model": nombre,
            "status": str(_valor(respuesta, "status", "deleted")),
        }

_MANAGER: OllamaManager | None = None
_MANAGER_LOCK = threading.Lock()


def obtener_manager() -> OllamaManager:
    global _MANAGER
    with _MANAGER_LOCK:
        if _MANAGER is None:
            _MANAGER = OllamaManager()
        return _MANAGER
