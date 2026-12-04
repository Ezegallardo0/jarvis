"""Sistema persistente de agentes modulares de JARVIS."""
from __future__ import annotations

import contextlib
import datetime
import json
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any, Callable

import config


TIPOS_AGENTE = (
    "conversacional",
    "investigacion",
    "automatizacion",
    "monitoreo",
    "personalizado",
)


def _ahora_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


class AgentStore:
    """Persistencia SQLite de agentes, configuración e historial de ejecuciones."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else (config.CARPETA_DATOS / "agents.db")
        self._lock = threading.RLock()
        self._inicializado = False

    @contextlib.contextmanager
    def _conectar(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def inicializar(self) -> None:
        with self._lock:
            if self._inicializado and self.db_path.exists():
                return
            with self._conectar() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS agentes (
                        id TEXT PRIMARY KEY,
                        nombre TEXT NOT NULL,
                        tipo TEXT NOT NULL,
                        descripcion TEXT NOT NULL,
                        instruccion TEXT NOT NULL DEFAULT '',
                        estado TEXT NOT NULL DEFAULT 'activo',
                        modo TEXT NOT NULL DEFAULT 'bajo_demanda',
                        configuracion_json TEXT NOT NULL DEFAULT '{}',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ejecuciones_agente (
                        id TEXT PRIMARY KEY,
                        agente_id TEXT NOT NULL,
                        tarea TEXT NOT NULL,
                        estado TEXT NOT NULL,
                        resultado TEXT NOT NULL DEFAULT '',
                        error TEXT NOT NULL DEFAULT '',
                        started_at TEXT NOT NULL,
                        finished_at TEXT
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_ejecuciones_agente "
                    "ON ejecuciones_agente(agente_id, started_at)"
                )
            self._inicializado = True
            self._asegurar_integrados()

    def _asegurar_integrados(self) -> None:
        builtins = (
            ("jarvis-conversacion", "Conversación", "conversacional",
             "Mantiene una conversación natural y usa herramientas solo cuando corresponde.",
             "bajo_demanda"),
            ("jarvis-investigacion", "Investigación", "investigacion",
             "Investiga en varias etapas y entrega respuestas con fuentes cuando estén disponibles.",
             "bajo_demanda"),
            ("jarvis-automatizacion", "Automatización", "automatizacion",
             "Planifica y ejecuta acciones conocidas con confirmación antes de operaciones importantes.",
             "bajo_demanda"),
            ("jarvis-monitoreo", "Monitoreo", "monitoreo",
             "Supervisa tareas y prepara resúmenes periódicos sin ejecutar acciones no solicitadas.",
             "continuo"),
        )
        with self._lock:
            for agente_id, nombre, tipo, descripcion, modo in builtins:
                if self.obtener(agente_id) is None:
                    self.crear(
                        nombre=nombre,
                        tipo=tipo,
                        descripcion=descripcion,
                        modo=modo,
                        agente_id=agente_id,
                        integrado=True,
                    )

    @staticmethod
    def _fila_agente(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        try:
            configuracion = json.loads(row["configuracion_json"] or "{}")
        except Exception:
            configuracion = {}
        return {
            "id": row["id"],
            "nombre": row["nombre"],
            "tipo": row["tipo"],
            "descripcion": row["descripcion"],
            "instruccion": row["instruccion"],
            "estado": row["estado"],
            "modo": row["modo"],
            "configuracion": configuracion if isinstance(configuracion, dict) else {},
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def crear(
        self,
        nombre: str,
        tipo: str,
        descripcion: str = "",
        instruccion: str = "",
        modo: str = "bajo_demanda",
        configuracion: dict[str, Any] | None = None,
        agente_id: str | None = None,
        integrado: bool = False,
    ) -> dict[str, Any]:
        self.inicializar()
        nombre = str(nombre or "").strip()
        tipo = str(tipo or "personalizado").strip().lower()
        if not nombre or len(nombre) > 100:
            raise ValueError("El nombre del agente debe tener entre 1 y 100 caracteres.")
        if tipo not in TIPOS_AGENTE:
            raise ValueError("Tipo de agente no válido.")
        if modo not in ("bajo_demanda", "programado", "continuo"):
            raise ValueError("Modo de ejecución no válido.")
        ahora = _ahora_iso()
        agente_id = str(agente_id or uuid.uuid4())
        data = json.dumps(configuracion or {}, ensure_ascii=False)
        with self._lock, self._conectar() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO agentes
                (id, nombre, tipo, descripcion, instruccion, estado, modo,
                 configuracion_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 'activo', ?, ?, COALESCE(
                    (SELECT created_at FROM agentes WHERE id=?), ?
                ), ?)
                """,
                (
                    agente_id, nombre, tipo, str(descripcion).strip(),
                    str(instruccion).strip(), modo, data,
                    agente_id, ahora, ahora,
                ),
            )
            row = conn.execute("SELECT * FROM agentes WHERE id=?", (agente_id,)).fetchone()
        return self._fila_agente(row)

    def obtener(self, agente_id: str) -> dict[str, Any] | None:
        self.inicializar()
        with self._lock, self._conectar() as conn:
            row = conn.execute("SELECT * FROM agentes WHERE id=?", (str(agente_id),)).fetchone()
        return self._fila_agente(row)

    def listar(self) -> list[dict[str, Any]]:
        self.inicializar()
        with self._lock, self._conectar() as conn:
            rows = conn.execute("SELECT * FROM agentes ORDER BY tipo, nombre").fetchall()
        return [a for row in rows if (a := self._fila_agente(row)) is not None]

    def actualizar(self, agente_id: str, cambios: dict[str, Any]) -> dict[str, Any] | None:
        self.inicializar()
        actual = self.obtener(agente_id)
        if actual is None:
            return None
        nombre = str(cambios.get("nombre", actual["nombre"])).strip()
        tipo = str(cambios.get("tipo", actual["tipo"])).strip().lower()
        modo = str(cambios.get("modo", actual["modo"])).strip()
        estado = str(cambios.get("estado", actual["estado"])).strip()
        if not nombre or len(nombre) > 100:
            raise ValueError("El nombre del agente debe tener entre 1 y 100 caracteres.")
        if tipo not in TIPOS_AGENTE:
            raise ValueError("Tipo de agente no válido.")
        if modo not in ("bajo_demanda", "programado", "continuo"):
            raise ValueError("Modo de ejecución no válido.")
        if estado not in ("activo", "pausado", "deshabilitado"):
            raise ValueError("Estado de agente no válido.")
        descripcion = str(cambios.get("descripcion", actual["descripcion"])).strip()
        instruccion = str(cambios.get("instruccion", actual["instruccion"])).strip()
        configuracion = cambios.get("configuracion", actual["configuracion"])
        if not isinstance(configuracion, dict):
            raise ValueError("La configuración debe ser un objeto.")
        ahora = _ahora_iso()
        with self._lock, self._conectar() as conn:
            conn.execute(
                """
                UPDATE agentes SET nombre=?, tipo=?, descripcion=?, instruccion=?,
                estado=?, modo=?, configuracion_json=?, updated_at=? WHERE id=?
                """,
                (nombre, tipo, descripcion, instruccion, estado, modo,
                 json.dumps(configuracion, ensure_ascii=False), ahora, agente_id),
            )
        return self.obtener(agente_id)

    def eliminar(self, agente_id: str) -> bool:
        self.inicializar()
        if agente_id.startswith("jarvis-"):
            raise ValueError("Los agentes integrados no pueden eliminarse.")
        with self._lock, self._conectar() as conn:
            conn.execute("DELETE FROM ejecuciones_agente WHERE agente_id=?", (agente_id,))
            cur = conn.execute("DELETE FROM agentes WHERE id=?", (agente_id,))
        return cur.rowcount > 0

    def iniciar_ejecucion(self, agente_id: str, tarea: str) -> dict[str, Any]:
        self.inicializar()
        tarea = str(tarea or "").strip()
        if not tarea:
            raise ValueError("La tarea no puede estar vacía.")
        agente = self.obtener(agente_id)
        if agente is None:
            raise ValueError("El agente no existe.")
        if agente["estado"] != "activo":
            raise ValueError("El agente está pausado o deshabilitado.")
        ejecucion_id = uuid.uuid4().hex
        ahora = _ahora_iso()
        with self._lock, self._conectar() as conn:
            conn.execute(
                """
                INSERT INTO ejecuciones_agente
                (id, agente_id, tarea, estado, started_at)
                VALUES (?, ?, ?, 'ejecutando', ?)
                """,
                (ejecucion_id, agente_id, tarea, ahora),
            )
        return {"id": ejecucion_id, "agente": agente, "tarea": tarea}

    def finalizar_ejecucion(
        self,
        ejecucion_id: str,
        resultado: str = "",
        error: str = "",
    ) -> None:
        ahora = _ahora_iso()
        estado = "fallida" if error else "completada"
        with self._lock, self._conectar() as conn:
            conn.execute(
                """
                UPDATE ejecuciones_agente
                SET estado=?, resultado=?, error=?, finished_at=? WHERE id=?
                """,
                (estado, str(resultado).strip(), str(error).strip(), ahora, ejecucion_id),
            )

    def historial(self, agente_id: str | None = None, limite: int = 50) -> list[dict[str, Any]]:
        self.inicializar()
        limite = max(1, min(int(limite), 200))
        with self._lock, self._conectar() as conn:
            if agente_id:
                rows = conn.execute(
                    """
                    SELECT e.*, a.nombre AS agente_nombre
                    FROM ejecuciones_agente e
                    JOIN agentes a ON a.id=e.agente_id
                    WHERE e.agente_id=? ORDER BY e.started_at DESC LIMIT ?
                    """,
                    (str(agente_id), limite),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT e.*, a.nombre AS agente_nombre
                    FROM ejecuciones_agente e
                    JOIN agentes a ON a.id=e.agente_id
                    ORDER BY e.started_at DESC LIMIT ?
                    """,
                    (limite,),
                ).fetchall()
        return [dict(row) for row in rows]


def obtener_store(db_path: str | Path | None = None) -> AgentStore:
    global _STORE
    if _STORE is None or db_path is not None:
        _STORE = AgentStore(db_path)
    _STORE.inicializar()
    return _STORE


_STORE: AgentStore | None = None
