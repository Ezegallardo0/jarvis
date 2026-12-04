"""Persistencia local de conversaciones de JARVIS, separada de la memoria personal."""
from __future__ import annotations

import contextlib
import datetime
import json
import re
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any

import config


def _ahora_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


class ChatStore:
    """Almacén SQLite thread-safe para chats y mensajes."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else config.CARPETA_DATOS / "chats.db"
        self._lock = threading.RLock()
        self._inicializado = False

    @contextlib.contextmanager
    def _conectar(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("PRAGMA journal_mode=WAL")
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
                    CREATE TABLE IF NOT EXISTS conversaciones (
                        id TEXT PRIMARY KEY,
                        titulo TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        resumen TEXT NOT NULL DEFAULT '',
                        resumen_hasta INTEGER,
                        proyectos_relacionados TEXT NOT NULL DEFAULT '[]',
                        recuerdos_relacionados TEXT NOT NULL DEFAULT '[]'
                    )
                    """
                )
                cols_conv = {
                    r["name"]
                    for r in conn.execute("PRAGMA table_info(conversaciones)").fetchall()
                }
                if "proyectos_relacionados" not in cols_conv:
                    conn.execute(
                        "ALTER TABLE conversaciones ADD COLUMN proyectos_relacionados TEXT NOT NULL DEFAULT '[]'"
                    )
                if "recuerdos_relacionados" not in cols_conv:
                    conn.execute(
                        "ALTER TABLE conversaciones ADD COLUMN recuerdos_relacionados TEXT NOT NULL DEFAULT '[]'"
                    )
                conn.execute("PRAGMA user_version = 2")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS mensajes (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        conversacion_id TEXT NOT NULL REFERENCES conversaciones(id)
                            ON DELETE CASCADE,
                        rol TEXT NOT NULL CHECK (rol IN ('user', 'assistant')),
                        contenido TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_mensajes_conversacion "
                    "ON mensajes(conversacion_id, id)"
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS adjuntos_mensaje (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        mensaje_id INTEGER NOT NULL REFERENCES mensajes(id)
                            ON DELETE CASCADE,
                        nombre TEXT NOT NULL,
                        archivo TEXT NOT NULL UNIQUE,
                        tipo_mime TEXT NOT NULL,
                        tamano_bytes INTEGER NOT NULL
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_adjuntos_mensaje "
                    "ON adjuntos_mensaje(mensaje_id)"
                )
                conn.execute("PRAGMA user_version = 3")
            self._inicializado = True

    @staticmethod
    def _conversacion(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        try:
            proyectos = json.loads(row["proyectos_relacionados"] or "[]") if "proyectos_relacionados" in row.keys() else []
        except Exception:
            proyectos = []
        try:
            recuerdos = json.loads(row["recuerdos_relacionados"] or "[]") if "recuerdos_relacionados" in row.keys() else []
        except Exception:
            recuerdos = []
        return {
            "id": row["id"],
            "titulo": row["titulo"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "resumen": row["resumen"],
            "proyectos_relacionados": proyectos if isinstance(proyectos, list) else [],
            "recuerdos_relacionados": recuerdos if isinstance(recuerdos, list) else [],
        }

    def crear(self, titulo: str = "Nuevo chat") -> dict[str, Any]:
        self.inicializar()
        titulo = str(titulo or "Nuevo chat").strip()
        if not titulo or len(titulo) > 120:
            raise ValueError("El título debe tener entre 1 y 120 caracteres.")
        ahora = _ahora_iso()
        chat_id = str(uuid.uuid4())
        with self._lock, self._conectar() as conn:
            conn.execute(
                "INSERT INTO conversaciones (id, titulo, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (chat_id, titulo, ahora, ahora),
            )
            row = conn.execute(
                "SELECT * FROM conversaciones WHERE id = ?", (chat_id,)
            ).fetchone()
        return self._conversacion(row)

    def listar(self, consulta: str = "", limite: int = 100) -> list[dict[str, Any]]:
        self.inicializar()
        consulta = str(consulta or "").strip()
        with self._lock, self._conectar() as conn:
            if consulta:
                patron = f"%{consulta}%"
                rows = conn.execute(
                    """
                    SELECT DISTINCT c.* FROM conversaciones c
                    LEFT JOIN mensajes m ON m.conversacion_id = c.id
                    WHERE c.titulo LIKE ? OR m.contenido LIKE ?
                    ORDER BY c.updated_at DESC LIMIT ?
                    """,
                    (patron, patron, max(1, int(limite))),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM conversaciones ORDER BY updated_at DESC LIMIT ?",
                    (max(1, int(limite)),),
                ).fetchall()
        return [self._conversacion(row) for row in rows]

    def obtener(self, chat_id: str) -> dict[str, Any] | None:
        self.inicializar()
        with self._lock, self._conectar() as conn:
            row = conn.execute(
                "SELECT * FROM conversaciones WHERE id = ?", (str(chat_id),)
            ).fetchone()
            conversacion = self._conversacion(row)
            if conversacion is None:
                return None
            mensajes = [
                dict(mensaje)
                for mensaje in conn.execute(
                    "SELECT id, rol, contenido, created_at FROM mensajes "
                    "WHERE conversacion_id = ? ORDER BY id",
                    (str(chat_id),),
                ).fetchall()
            ]
            adjuntos_por_mensaje = {}
            for adjunto in conn.execute(
                """
                SELECT a.mensaje_id, a.nombre, a.archivo, a.tipo_mime,
                    a.tamano_bytes
                FROM adjuntos_mensaje a
                JOIN mensajes m ON m.id = a.mensaje_id
                WHERE m.conversacion_id = ?
                ORDER BY a.id
                """,
                (str(chat_id),),
            ).fetchall():
                adjuntos_por_mensaje.setdefault(adjunto["mensaje_id"], []).append(
                    {
                        "nombre": adjunto["nombre"],
                        "archivo": adjunto["archivo"],
                        "tipo_mime": adjunto["tipo_mime"],
                        "tamano_bytes": adjunto["tamano_bytes"],
                    }
                )
            for mensaje in mensajes:
                mensaje["adjuntos"] = adjuntos_por_mensaje.get(mensaje["id"], [])
            conversacion["mensajes"] = mensajes
            return conversacion

    def agregar_adjuntos(
        self, chat_id: str, mensaje_id: int, adjuntos: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Asocia metadatos de archivos locales a un mensaje del chat."""
        self.inicializar()
        if not isinstance(adjuntos, list) or not 1 <= len(adjuntos) <= 5:
            raise ValueError("Se requieren entre 1 y 5 adjuntos.")
        normalizados = []
        for adjunto in adjuntos:
            if not isinstance(adjunto, dict):
                raise ValueError("Los metadatos de un adjunto son inválidos.")
            nombre = str(adjunto.get("nombre", "")).strip()
            archivo = str(adjunto.get("archivo", "")).strip()
            tipo_mime = str(adjunto.get("tipo_mime", "")).strip().lower()
            tamano_bytes = adjunto.get("tamano_bytes")
            if (
                not nombre
                or len(nombre) > 255
                or not archivo
                or len(archivo) > 255
                or "/" in archivo
                or "\\" in archivo
                or archivo in {".", ".."}
                or not tipo_mime
                or len(tipo_mime) > 100
                or isinstance(tamano_bytes, bool)
                or not isinstance(tamano_bytes, int)
                or tamano_bytes < 0
            ):
                raise ValueError("Los metadatos de un adjunto son inválidos.")
            normalizados.append(
                (nombre, archivo, tipo_mime, tamano_bytes)
            )
        with self._lock, self._conectar() as conn:
            mensaje = conn.execute(
                "SELECT 1 FROM mensajes WHERE id = ? AND conversacion_id = ?",
                (int(mensaje_id), str(chat_id)),
            ).fetchone()
            if mensaje is None:
                raise ValueError("El mensaje no pertenece a esta conversación.")
            conn.executemany(
                """
                INSERT INTO adjuntos_mensaje
                    (mensaje_id, nombre, archivo, tipo_mime, tamano_bytes)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (int(mensaje_id), nombre, archivo, tipo_mime, tamano_bytes)
                    for nombre, archivo, tipo_mime, tamano_bytes in normalizados
                ],
            )
        return [
            {
                "nombre": nombre,
                "archivo": archivo,
                "tipo_mime": tipo_mime,
                "tamano_bytes": tamano_bytes,
            }
            for nombre, archivo, tipo_mime, tamano_bytes in normalizados
        ]

    def obtener_adjunto(self, archivo: str) -> dict[str, Any] | None:
        """Busca un adjunto asociado a un mensaje sin exponer rutas locales."""
        self.inicializar()
        with self._lock, self._conectar() as conn:
            row = conn.execute(
                """
                SELECT nombre, archivo, tipo_mime, tamano_bytes
                FROM adjuntos_mensaje WHERE archivo = ?
                """,
                (str(archivo),),
            ).fetchone()
        return dict(row) if row is not None else None

    def agregar_mensaje(
        self, chat_id: str, rol: str, contenido: str
    ) -> dict[str, Any]:
        self.inicializar()
        rol = str(rol or "").strip()
        contenido = str(contenido or "").strip()
        if rol not in ("user", "assistant"):
            raise ValueError("El rol debe ser 'user' o 'assistant'.")
        if not contenido:
            raise ValueError("El mensaje no puede estar vacío.")
        ahora = _ahora_iso()
        with self._lock, self._conectar() as conn:
            existe = conn.execute(
                "SELECT titulo FROM conversaciones WHERE id = ?", (str(chat_id),)
            ).fetchone()
            if existe is None:
                raise ValueError("La conversación no existe.")
            cur = conn.execute(
                "INSERT INTO mensajes (conversacion_id, rol, contenido, created_at) "
                "VALUES (?, ?, ?, ?)",
                (str(chat_id), rol, contenido, ahora),
            )
            titulo = existe["titulo"]
            if rol == "user" and titulo == "Nuevo chat":
                titulo = contenido[:57].strip()
                if len(contenido) > 57:
                    titulo += "..."
            conn.execute(
                "UPDATE conversaciones SET titulo = ?, updated_at = ? WHERE id = ?",
                (titulo, ahora, str(chat_id)),
            )
            mensaje_id = cur.lastrowid
            row = conn.execute(
                "SELECT id, rol, contenido, created_at FROM mensajes WHERE id = ?",
                (mensaje_id,),
            ).fetchone()
        return dict(row)

    def renombrar(self, chat_id: str, titulo: str) -> dict[str, Any] | None:
        self.inicializar()
        titulo = str(titulo or "").strip()
        if not titulo or len(titulo) > 120:
            raise ValueError("El título debe tener entre 1 y 120 caracteres.")
        with self._lock, self._conectar() as conn:
            cur = conn.execute(
                "UPDATE conversaciones SET titulo = ? WHERE id = ?",
                (titulo, str(chat_id)),
            )
            row = (
                conn.execute(
                    "SELECT * FROM conversaciones WHERE id = ?", (str(chat_id),)
                ).fetchone()
                if cur.rowcount
                else None
            )
        return self._conversacion(row)

    def eliminar(self, chat_id: str) -> bool:
        self.inicializar()
        with self._lock, self._conectar() as conn:
            cur = conn.execute(
                "DELETE FROM conversaciones WHERE id = ?", (str(chat_id),)
            )
        return cur.rowcount > 0

    def contexto(self, chat_id: str, limite_reciente: int = 16) -> dict[str, Any]:
        self.inicializar()
        with self._lock, self._conectar() as conn:
            row = conn.execute(
                "SELECT resumen, resumen_hasta FROM conversaciones WHERE id = ?",
                (str(chat_id),),
            ).fetchone()
            if row is None:
                raise ValueError("La conversación no existe.")
            parametros: list[Any] = [str(chat_id)]
            filtro = ""
            if row["resumen_hasta"] is not None:
                filtro = " AND id > ?"
                parametros.append(row["resumen_hasta"])
            parametros.append(max(1, int(limite_reciente)))
            mensajes = conn.execute(
                "SELECT rol, contenido FROM mensajes WHERE conversacion_id = ?"
                f"{filtro} ORDER BY id DESC LIMIT ?",
                parametros,
            ).fetchall()
        return {
            "resumen": row["resumen"],
            "mensajes": [
                {"role": item["rol"], "content": item["contenido"]}
                for item in reversed(mensajes)
            ],
        }

    def resumen_pendiente(
        self, chat_id: str, mantener_recientes: int = 16, minimo: int = 32
    ) -> dict[str, Any] | None:
        self.inicializar()
        with self._lock, self._conectar() as conn:
            row = conn.execute(
                "SELECT resumen, resumen_hasta FROM conversaciones WHERE id = ?",
                (str(chat_id),),
            ).fetchone()
            if row is None:
                return None
            filtro = "conversacion_id = ?"
            parametros: list[Any] = [str(chat_id)]
            if row["resumen_hasta"] is not None:
                filtro += " AND id > ?"
                parametros.append(row["resumen_hasta"])
            cantidad = conn.execute(
                f"SELECT COUNT(*) FROM mensajes WHERE {filtro}", parametros
            ).fetchone()[0]
            cantidad_a_resumir = cantidad - max(1, int(mantener_recientes))
            if cantidad_a_resumir < max(1, int(minimo)):
                return None
            filas = conn.execute(
                f"SELECT id, rol, contenido FROM mensajes WHERE {filtro} "
                "ORDER BY id LIMIT ?",
                (*parametros, cantidad_a_resumir),
            ).fetchall()
        if not filas:
            return None
        return {
            "resumen_anterior": row["resumen"],
            "mensajes": [
                {"role": item["rol"], "content": item["contenido"]}
                for item in filas
            ],
            "hasta": filas[-1]["id"],
        }

    def guardar_resumen(self, chat_id: str, resumen: str, hasta: int) -> bool:
        self.inicializar()
        resumen = str(resumen or "").strip()
        if not resumen:
            raise ValueError("El resumen no puede estar vacío.")
        with self._lock, self._conectar() as conn:
            cur = conn.execute(
                "UPDATE conversaciones SET resumen = ?, resumen_hasta = ? WHERE id = ?",
                (resumen, int(hasta), str(chat_id)),
            )
        return cur.rowcount > 0

    def vincular_contexto(
        self,
        chat_id: str,
        proyecto: str = "",
        recuerdo_id: int | None = None,
    ) -> dict[str, Any] | None:
        """Asocia un proyecto o recuerdo a una conversación existente."""
        self.inicializar()
        with self._lock, self._conectar() as conn:
            row = conn.execute(
                "SELECT * FROM conversaciones WHERE id = ?", (str(chat_id),)
            ).fetchone()
            conv = self._conversacion(row)
            if conv is None:
                return None
            proyectos = list(conv["proyectos_relacionados"])
            recuerdos = list(conv["recuerdos_relacionados"])
            proy_limpio = str(proyecto or "").strip()
            if proy_limpio and proy_limpio not in proyectos:
                proyectos.append(proy_limpio)
            if recuerdo_id is not None and int(recuerdo_id) not in recuerdos:
                recuerdos.append(int(recuerdo_id))
            conn.execute(
                "UPDATE conversaciones SET proyectos_relacionados = ?, recuerdos_relacionados = ? WHERE id = ?",
                (
                    json.dumps(proyectos, ensure_ascii=False),
                    json.dumps(recuerdos, ensure_ascii=False),
                    str(chat_id),
                ),
            )
            row = conn.execute(
                "SELECT * FROM conversaciones WHERE id = ?", (str(chat_id),)
            ).fetchone()
        return self._conversacion(row)

    def buscar_contexto_cruzado(
        self,
        consulta: str,
        excluir_chat_id: str | None = None,
        limite: int = 3,
    ) -> list[dict[str, Any]]:
        """Recupera resúmenes o fragmentos relevantes de otros chats previos."""
        self.inicializar()
        palabras = [p for p in re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9_]{3,}", str(consulta or ""))]
        if not palabras:
            return []
        palabras = palabras[:6]
        coincidencias: dict[str, dict[str, Any]] = {}
        with self._lock, self._conectar() as conn:
            for palabra in palabras:
                patron = f"%{palabra}%"
                rows = conn.execute(
                    """
                    SELECT DISTINCT c.* FROM conversaciones c
                    LEFT JOIN mensajes m ON m.conversacion_id = c.id
                    WHERE (? IS NULL OR c.id != ?)
                      AND (c.titulo LIKE ? OR c.resumen LIKE ? OR m.contenido LIKE ?)
                    ORDER BY c.updated_at DESC
                    LIMIT ?
                    """,
                    (excluir_chat_id, excluir_chat_id, patron, patron, patron, int(limite)),
                ).fetchall()
                for row in rows:
                    conv = self._conversacion(row)
                    if conv and conv["id"] not in coincidencias:
                        coincidencias[conv["id"]] = conv
                        if len(coincidencias) >= limite:
                            return list(coincidencias.values())
        return list(coincidencias.values())
