import queue
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import google_integration
import launcher
import live_voice
import spotyfyTools
import ui


class _Oido:
    def __init__(self):
        self.pausar_escucha = threading.Event()
        self.microfono_silenciado = threading.Event()
        self.cerrar = mock.Mock()


class CicloVidaAplicacionTests(unittest.TestCase):
    def crear_lanzador(self):
        lanzador = launcher.Lanzador.__new__(launcher.Lanzador)
        lanzador.cerrando = threading.Event()
        lanzador._escucha_pausada = threading.Event()
        lanzador._modo_lock = threading.Lock()
        lanzador._pedidos_lock = threading.Lock()
        lanzador._mensajes_lock = threading.Lock()
        lanzador._mensajes_estado = {}
        lanzador._respuesta_lista = threading.Event()
        lanzador.pedidos = queue.Queue()
        lanzador._pedido_en_curso = False
        lanzador._live_cancelar_generacion = threading.Event()
        lanzador._live_manager = None
        lanzador._live_thread = None
        lanzador._escucha_hilo = None
        lanzador._publicar_info = mock.Mock()
        lanzador._publicar_live = mock.Mock()
        lanzador._estado = mock.Mock()
        lanzador.bus = mock.Mock()
        lanzador.asistente_activo = True
        lanzador.modo = "voz"
        lanzador.live_activo = False
        lanzador.live_silenciado = False
        lanzador.oido = _Oido()
        return lanzador

    def test_pausar_libera_microfono_descarta_voz_y_reanudar_reinicia_una_escucha(self):
        lanzador = self.crear_lanzador()
        oido = lanzador.oido
        lanzador.pedidos.put(("comando", "voz", None, "solicitud-voz", None))
        lanzador.pedidos.put(("mensaje", "texto", None, "solicitud-texto", None))
        lanzador._mensajes_estado["solicitud-voz"] = "encolado"
        lanzador._mensajes_estado["solicitud-texto"] = "encolado"
        lanzador._iniciar_escucha = mock.Mock()

        with mock.patch.object(launcher.voice, "detener_audio"):
            self.assertTrue(lanzador._pausar_escucha())

        self.assertTrue(lanzador._escucha_pausada.is_set())
        self.assertEqual(lanzador.modo, "texto")
        self.assertTrue(oido.pausar_escucha.is_set())
        self.assertTrue(oido.microfono_silenciado.is_set())
        oido.cerrar.assert_called_once_with()
        self.assertIsNone(lanzador.oido)
        self.assertEqual(lanzador.pedidos.get_nowait()[1], "texto")
        self.assertEqual(lanzador._mensajes_estado["solicitud-voz"], "error")

        with mock.patch.object(launcher.voice, "reanudar_audio"):
            self.assertTrue(lanzador._reanudar_escucha())

        self.assertFalse(lanzador._escucha_pausada.is_set())
        self.assertEqual(lanzador.modo, "voz")
        lanzador._iniciar_escucha.assert_called_once_with(None)

    def test_hablar_no_inicia_tts_mientras_esta_pausado(self):
        lanzador = self.crear_lanzador()
        lanzador._escucha_pausada.set()
        lanzador._tts_lock = threading.Lock()
        lanzador.elevenlabs_api_key = ""
        lanzador.cartesia_api_key = ""

        with (
            mock.patch.object(launcher.voice, "hablar") as hablar,
            mock.patch.object(launcher.config, "VOZ_SILENCIADA", False),
        ):
            self.assertIsNone(lanzador._hablar("respuesta"))

        hablar.assert_not_called()

    def test_cerrar_detiene_recursos_de_jarvis_y_es_idempotente(self):
        lanzador = self.crear_lanzador()
        manager = lanzador._live_manager = mock.Mock()
        manager.stop.side_effect = RuntimeError("LIVE failed to stop")
        lanzador.hud_servidor = mock.Mock()
        lanzador.raiz = mock.Mock()
        google = mock.Mock()

        with (
            mock.patch.object(launcher.voice, "detener_audio"),
            mock.patch.object(spotyfyTools, "detener") as detener_spotify,
            mock.patch("tools.solicitar_detencion") as detener_herramientas,
            mock.patch.dict(sys.modules, {"google_integration": google}),
        ):
            lanzador.cerrar()
            lanzador.cerrar()

        self.assertTrue(lanzador.cerrando.is_set())
        self.assertTrue(lanzador._escucha_pausada.is_set())
        lanzador.oido.cerrar.assert_called_once_with()
        manager.stop.assert_called_once_with()
        lanzador.hud_servidor.detener.assert_called_once_with()
        lanzador.raiz.destroy.assert_called_once_with()
        detener_herramientas.assert_called_once_with()
        detener_spotify.assert_called_once_with()
        google.detener_oauth_activo.assert_called_once_with()

    def test_detener_live_cierra_el_puente_de_audio(self):
        manager = live_voice.LiveVoiceManager(
            credential_resolver=lambda _provider: "",
            tool_executor=lambda *_args: None,
            on_event=lambda *_args, **_kwargs: None,
            tool_schemas=lambda: [],
        )
        bridge = mock.Mock()
        session_stop = threading.Event()
        manager._provider = SimpleNamespace(bridge=bridge)
        manager._session_stop = session_stop

        manager.stop()

        self.assertTrue(session_stop.is_set())
        self.assertTrue(manager._stop_event.is_set())
        bridge.close.assert_called_once_with()

    def test_cerrar_interrumpe_el_servidor_local_de_oauth(self):
        class Handler:
            pass

        servidor = google_integration.http.server.HTTPServer(
            ("127.0.0.1", 0), Handler
        )
        evento = threading.Event()
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        with google_integration._OAUTH_SERVERS_LOCK:
            google_integration._OAUTH_SERVERS.append((servidor, hilo, evento))
        hilo.start()

        google_integration.detener_oauth_activo()

        self.assertTrue(evento.is_set())
        self.assertFalse(hilo.is_alive())
        self.assertEqual(servidor.fileno(), -1)

    def test_servidor_hud_cierra_socket_y_detiene_workers(self):
        servidor = ui.Servidor.__new__(ui.Servidor)
        servidor._detener = threading.Event()
        httpd = servidor.httpd = mock.Mock()
        servidor._servidor_hilo = None
        servidor._stats_hilo = None

        servidor.detener()

        self.assertTrue(servidor._detener.is_set())
        self.assertIsNone(servidor.httpd)
        httpd.shutdown.assert_called_once_with()
        httpd.server_close.assert_called_once_with()

    def test_hud_usa_confirmacion_de_salida_propietaria(self):
        html = (
            Path(__file__).resolve().parent.parent / "hud" / "index.html"
        ).read_text(encoding="utf-8")

        self.assertIn('id="exit-modal" role="dialog"', html)
        self.assertIn('id="exit-cancel" type="button">Cancelar</button>', html)
        self.assertIn('id="exit-confirm" class="exit-confirm" type="button">Cerrar Jarvis</button>', html)
        self.assertNotIn("confirm('¿Cerrar ' + NOMBRE", html)


if __name__ == "__main__":
    unittest.main()
