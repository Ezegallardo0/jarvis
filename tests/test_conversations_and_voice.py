"""Pruebas de conversaciones persistentes, continuidad, voz en respuestas y HUD."""
import queue
import re
import sqlite3
import tempfile
import threading
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

import chat_system
import config
import core_engine
import launcher
import memory_system
import tools
import voice


class ConversacionesYContinuidadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.chat_store = chat_system.ChatStore(db_path=self.base / "chats.db")
        self.mem_store = memory_system.MemoryStore(
            db_path=self.base / "memoria.db",
            json_legacy_path=self.base / "memoria.json",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_ciclo_completo_chat_persistente_y_busqueda(self):
        chat = self.chat_store.crear("Proyecto Fenixia")
        self.chat_store.agregar_mensaje(chat["id"], "user", "Estoy desarrollando Fenixia con Java y MySQL.")
        self.chat_store.agregar_mensaje(chat["id"], "assistant", "Perfecto, anotado el stack de Fenixia.")

        encontrados = self.chat_store.listar(consulta="MySQL")
        self.assertEqual(len(encontrados), 1)
        self.assertEqual(encontrados[0]["id"], chat["id"])

        renombrado = self.chat_store.renombrar(chat["id"], "Fenixia Backend")
        self.assertEqual(renombrado["titulo"], "Fenixia Backend")

        reabierto = self.chat_store.obtener(chat["id"])
        self.assertEqual(len(reabierto["mensajes"]), 2)

        self.assertTrue(self.chat_store.eliminar(chat["id"]))
        self.assertIsNone(self.chat_store.obtener(chat["id"]))

    def test_resumen_persistente_y_contexto_cruzado_entre_chats(self):
        c1 = self.chat_store.crear("Chat Fenixia")
        for i in range(6):
            self.chat_store.agregar_mensaje(c1["id"], "user", f"Mensaje {i} sobre Fenixia y Java.")
            self.chat_store.agregar_mensaje(c1["id"], "assistant", f"Respuesta {i} sobre MySQL.")
        pendiente = self.chat_store.resumen_pendiente(c1["id"], mantener_recientes=4, minimo=4)
        self.assertIsNotNone(pendiente)
        self.chat_store.guardar_resumen(c1["id"], "Fenixia usa Java y MySQL.", pendiente["hasta"])

        ctx = self.chat_store.contexto(c1["id"], limite_reciente=4)
        self.assertEqual(ctx["resumen"], "Fenixia usa Java y MySQL.")
        self.assertEqual(len(ctx["mensajes"]), 4)

        c2 = self.chat_store.crear("Nuevo chat")
        cruzado = self.chat_store.buscar_contexto_cruzado("Fenixia Java", excluir_chat_id=c2["id"])
        self.assertEqual(len(cruzado), 1)
        self.assertEqual(cruzado[0]["id"], c1["id"])

    def test_migracion_esquema_memoria_y_recuperacion_proyecto_entre_chats(self):
        legacy_db = self.base / "legacy_mem.db"
        conn = sqlite3.connect(str(legacy_db))
        conn.execute(
            """
            CREATE TABLE recuerdos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                categoria TEXT NOT NULL,
                titulo TEXT NOT NULL DEFAULT '',
                contenido TEXT NOT NULL,
                proyecto TEXT NOT NULL DEFAULT '',
                etiquetas TEXT NOT NULL DEFAULT '[]',
                metadata_json TEXT NOT NULL DEFAULT '{}',
                confirmado INTEGER NOT NULL DEFAULT 1,
                expires_at TEXT DEFAULT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                access_count INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.commit()
        conn.close()

        migrated = memory_system.MemoryStore(db_path=legacy_db, json_legacy_path=self.base / "no.json")
        res = migrated.agregar(
            "Proyecto Fenixia desarrollado con Java y MySQL.",
            categoria="proyectos",
            titulo="Fenixia",
            proyecto="Fenixia",
            conversacion_id="chat-1",
        )
        self.assertEqual(res["estado"], "creado")
        dec = migrated.agregar(
            "Usar MySQL 8 para Fenixia",
            categoria="decisiones",
            proyecto="Fenixia",
            conversacion_id="chat-1",
        )
        self.assertEqual(dec["estado"], "creado")

        prompt = migrated.formatear_para_prompt("Quiero seguir trabajando en Fenixia", conversacion_id="chat-2")
        self.assertIn("Java y MySQL", prompt)
        self.assertIn("MySQL 8", prompt)

    def test_saludo_segun_horario_y_respuesta_siempre_por_voz_en_texto(self):
        self.assertIn("Buenos días, Eze", launcher.Lanzador._saludo_segun_horario("Eze", hora=9))
        self.assertIn("Buenas tardes, Eze", launcher.Lanzador._saludo_segun_horario("Eze", hora=15))
        self.assertIn("Buenas noches, Eze", launcher.Lanzador._saludo_segun_horario("Eze", hora=22))

        lanzador = launcher.Lanzador.__new__(launcher.Lanzador)
        lanzador.raiz = mock.Mock()
        lanzador.bus = mock.Mock()
        lanzador.cerrando = threading.Event()
        lanzador.pedidos = queue.Queue()
        lanzador._pedidos_lock = threading.Lock()
        lanzador._cerebro_lock = threading.RLock()
        lanzador._respuesta_lista = threading.Event()
        lanzador._pedido_en_curso = False
        lanzador.asistente_activo = True
        lanzador.modo = "texto"
        lanzador.ia_estado = "conectado"
        lanzador.ia_error = ""
        lanzador.ia_proveedor_activo = "gemini"
        lanzador.ultima_latencia_ms = None
        lanzador.chat_store = self.chat_store
        chat = self.chat_store.crear("Chat antiguo")
        lanzador.active_chat_id = chat["id"]
        lanzador._publicar_info = mock.Mock()
        lanzador._agregar_mensaje = mock.Mock()
        lanzador._estado = mock.Mock()
        lanzador._notificar = mock.Mock()
        lanzador._confirmar = mock.Mock(return_value=True)
        lanzador._clave_para_core = mock.Mock(return_value="clave")
        lanzador._configurar_cerebro = mock.Mock()
        lanzador._iniciar_escucha = mock.Mock()
        lanzador._hablar = mock.Mock(return_value=None)

        cerebro = mock.Mock()
        cerebro.verificar.return_value = None
        cerebro.ia_estado = "conectado"
        cerebro.proveedor = "gemini"
        cerebro.responder.side_effect = lambda _t: (
            lanzador.cerrando.set(),
            "Seguimos con Fenixia.",
        )[1]

        lanzador._encolar_pedido("Quiero seguir trabajando en Fenixia", "texto", chat_id=chat["id"])
        with (
            mock.patch("brain.crear_cerebro", return_value=cerebro),
            mock.patch.object(core_engine, "procesar_comando_local", return_value=None),
            mock.patch.object(voice, "cambiar_modo_silencio", return_value=None),
            mock.patch.object(config, "USAR_VOZ", True),
            mock.patch.object(config, "VOZ_SILENCIADA", False),
            mock.patch.object(tools, "NOTIFICAR"),
            mock.patch.object(tools, "CONFIRMAR"),
        ):
            lanzador._iniciar_asistente("gemini", "clave")

        lanzador._hablar.assert_any_call("Seguimos con Fenixia.")

    def test_error_de_vision_se_responde_localmente_sin_llamar_al_proveedor(self):
        lanzador = launcher.Lanzador.__new__(launcher.Lanzador)
        lanzador.cerrando = threading.Event()
        lanzador._escucha_pausada = threading.Event()
        lanzador._live_cancelar_generacion = threading.Event()
        lanzador._modo_lock = threading.Lock()
        lanzador._pedidos_lock = threading.Lock()
        lanzador._mensajes_lock = threading.Lock()
        lanzador._mensajes_estado = {}
        lanzador._cerebro_lock = threading.RLock()
        lanzador._cerebro_ready = threading.Event()
        lanzador._respuesta_lista = threading.Event()
        lanzador.pedidos = queue.Queue()
        lanzador._pedido_en_curso = False
        lanzador._accion_pendiente = None
        lanzador._live_manager = None
        lanzador.live_activo = False
        lanzador.live_silenciado = False
        lanzador.asistente_activo = True
        lanzador.modo = "texto"
        lanzador.ia_estado = "conectado"
        lanzador.ia_error = ""
        lanzador.ia_proveedor_activo = "gemini"
        lanzador.ultima_latencia_ms = None
        lanzador.chat_store = self.chat_store
        chat = self.chat_store.crear("Imagen sin visión")
        lanzador.active_chat_id = chat["id"]
        lanzador.bus = mock.Mock()
        lanzador._publicar_info = mock.Mock()
        lanzador._agregar_mensaje = mock.Mock()
        lanzador._estado = mock.Mock()
        lanzador._notificar = mock.Mock()
        lanzador._confirmar = mock.Mock(return_value=True)
        lanzador._configurar_cerebro = mock.Mock()
        lanzador._clave_para_core = mock.Mock(return_value="clave")
        lanzador._guardar_accion_pendiente = mock.Mock()
        lanzador._hablar = mock.Mock(
            side_effect=lambda _texto: lanzador.cerrando.set()
        )
        lanzador._consumir_accion_pendiente = mock.Mock(return_value=None)
        metadatos = [{
            "nombre": "captura.png",
            "archivo": "adjunto_0123456789abcdef_captura.png",
            "tipo_mime": "image/png",
            "tamano_bytes": 128,
            "vision_error": "No se analizó visualmente: el modelo no admite imágenes.",
        }]
        with mock.patch.object(core_engine, "registrar_mensaje"):
            lanzador._encolar_pedido(
                "¿Qué aparece?",
                "texto",
                contexto_archivos="Imagen adjunta sin análisis visual.",
                solicitud_id="vision-local-1",
                chat_id=chat["id"],
                adjuntos=metadatos,
            )
        cerebro = mock.Mock()
        cerebro.verificar.return_value = None
        cerebro.ia_estado = "conectado"
        cerebro.proveedor = "gemini"
        cerebro.responder_sobre_archivos = mock.Mock()

        with (
            mock.patch("brain.crear_cerebro", return_value=cerebro),
            mock.patch.object(core_engine, "registrar_mensaje"),
            mock.patch.object(voice, "cambiar_modo_silencio", return_value=None),
            mock.patch.object(config, "PROVEEDOR_IA", "gemini"),
            mock.patch.object(config, "USAR_VOZ", True),
            mock.patch.object(config, "VOZ_SILENCIADA", False),
            mock.patch.object(tools, "NOTIFICAR"),
            mock.patch.object(tools, "CONFIRMAR"),
        ):
            lanzador._iniciar_asistente("gemini", "clave")

        cerebro.responder_sobre_archivos.assert_not_called()
        lanzador._configurar_cerebro.assert_not_called()
        self.assertIn("no envié", lanzador._hablar.call_args.args[0].lower())
        recuperado = self.chat_store.obtener(chat["id"])
        self.assertEqual(recuperado["mensajes"][0]["adjuntos"][0]["archivo"], metadatos[0]["archivo"])

    def test_hud_sin_ids_duplicados_y_con_secciones_principales(self):
        html = (Path(__file__).resolve().parent.parent / "hud" / "index.html").read_text(encoding="utf-8")
        ids = re.findall(r'\bid="([^"]+)"', html)
        duplicados = [k for k, v in Counter(ids).items() if v > 1]
        self.assertEqual(duplicados, [], f"IDs duplicados en HUD: {duplicados}")
        for requerido in (
            "nav-inicio",
            "nav-asistente",
            "nav-chat",
            "nav-chats",
            "nav-memoria",
            "nav-proyectos",
            "nav-automatizaciones",
            "nav-conexiones",
            "nav-ai-clients",
            "nav-agentes",
            "nav-registros",
            "nav-config",
            "chats-list",
            "proj-grid",
            "models-local-list",
        ):
            self.assertIn(f'id="{requerido}"', html)
        self.assertIn('<body data-estado="espera" data-view="inicio">', html)
        self.assertIn('<nav class="sidebar-navigation" aria-label="Navegación principal">', html)
        for ruta in ("asistente", "chat", "chats", "inicio"):
            self.assertIn(f"vista:'{ruta}'", html)
        self.assertIn('body[data-view="asistente"] .hud-center', html)
        self.assertIn('body[data-view="chats"] #chats-modal', html)

    def test_activacion_sin_transcripcion_no_responde_con_frase_de_relleno(self):
        fuente = Path(launcher.__file__).read_text(encoding="utf-8")
        self.assertNotIn("Te escucho. ¿Qué necesitás?", fuente)
        configuracion = (Path(launcher.__file__).parent / "config.py").read_text(
            encoding="utf-8"
        )
        self.assertRegex(configuracion, r"VENTANA_CONVERSACION_SEG\s*=\s*30\b")

    def test_adjuntos_usan_dialogos_propios_y_conservan_la_conversion_base64(self):
        html = (Path(__file__).resolve().parent.parent / "hud" / "index.html").read_text(encoding="utf-8")
        self.assertNotRegex(
            html,
            r"\b(?:window\.)?(?:confirm|prompt|alert)\s*\(",
        )
        self.assertLess(
            html.index("async function archivoEnBase64(file)"),
            html.index("async function agregarArchivos(archivos)"),
        )
        self.assertIn("dialogoJarvis({", html)
        self.assertIn("adjuntosPendientesPorChat", html)


if __name__ == "__main__":
    unittest.main()
