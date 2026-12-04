"""Pruebas deterministas del ciclo de voz sin dispositivos de audio reales."""
import json
import threading
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import audio_aec
import config
import launcher
import voice
from voice_state import VoiceState, VoiceStateMachine


class VoiceStateTests(unittest.TestCase):
    def test_transiciones_y_cierre_terminal(self):
        state = VoiceStateMachine()

        self.assertEqual(state.snapshot()["state"], VoiceState.STANDBY.value)
        self.assertEqual(
            state.transition(VoiceState.LISTENING)["sequence"], 1
        )
        self.assertEqual(
            state.transition(VoiceState.PROCESSING)["state"],
            VoiceState.PROCESSING.value,
        )
        self.assertEqual(
            state.transition(VoiceState.SPEAKING)["state"],
            VoiceState.SPEAKING.value,
        )
        self.assertEqual(
            state.transition(VoiceState.INTERRUPTED)["state"],
            VoiceState.INTERRUPTED.value,
        )
        state.transition(VoiceState.STOPPING)
        with self.assertRaises(ValueError):
            state.transition(VoiceState.LISTENING)

    def test_actualizaciones_concurrentes_se_serializan(self):
        state = VoiceStateMachine()
        inicio = threading.Barrier(9)

        def alternar():
            inicio.wait()
            for _ in range(50):
                state.transition(VoiceState.LISTENING)
                state.transition(VoiceState.PROCESSING)

        hilos = [threading.Thread(target=alternar) for _ in range(8)]
        for hilo in hilos:
            hilo.start()
        inicio.wait()
        for hilo in hilos:
            hilo.join()

        self.assertEqual(state.snapshot()["state"], VoiceState.PROCESSING.value)
        self.assertGreaterEqual(state.snapshot()["sequence"], 2)
        self.assertLessEqual(state.snapshot()["sequence"], 800)

    def test_activacion_por_palabra_devuelve_solo_el_pedido(self):
        oido = voice.Oido.__new__(voice.Oido)
        oido.pausar_escucha = threading.Event()
        oido.bloqueo_audio = threading.Lock()
        oido.grabar_frase = mock.Mock(return_value=np.zeros(16_000, dtype=np.float32))
        oido.transcribir = mock.Mock(return_value="Jarvis, abrí Visual Studio Code")
        oido.ultima_transcripcion_id = "wake-1"
        recibidos = []

        pedido = oido.esperar_activacion(recibidos.append)

        self.assertEqual(pedido, "abri visual studio code")
        self.assertEqual(recibidos, ["Jarvis, abrí Visual Studio Code"])

    def test_aplauso_opcional_abre_conversacion_sin_generar_comando(self):
        oido = voice.Oido.__new__(voice.Oido)
        oido.pausar_escucha = threading.Event()
        oido.bloqueo_audio = threading.Lock()
        oido.grabar_frase = mock.Mock(return_value=np.zeros(16_000, dtype=np.float32))
        oido.transcribir = mock.Mock()

        with (
            mock.patch.object(config, "ACTIVACION_APLAUSO", True),
            mock.patch.object(voice, "es_aplauso", return_value=True),
        ):
            resultado = oido.esperar_activacion()

        self.assertEqual(resultado, "")
        oido.transcribir.assert_not_called()

    def test_detector_aplauso_distingue_impulso_breve_de_senal_sostenida(self):
        aplauso = np.zeros(16_000, dtype=np.float32)
        aplauso[4_000:4_320] = 0.8
        voz_sostenida = np.sin(
            np.linspace(0, 2 * np.pi * 140 * 0.6, 16_000, endpoint=False)
        ).astype(np.float32) * 0.1

        self.assertTrue(voice.es_aplauso(aplauso))
        self.assertFalse(voice.es_aplauso(voz_sostenida))

    def test_preferencias_nuevas_se_leen_sin_cambiar_claves_anteriores(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "dispositivos_audio.json"
            ruta.write_text(
                json.dumps({
                    "proveedor": "ollama",
                    "ventana_conversacion_seg": 25,
                    "silencio_fin_intervencion_ms": 1400,
                    "palabra_activacion": "asistente",
                    "activacion_aplauso": True,
                    "activacion_wake_word": True,
                }),
                encoding="utf-8",
            )
            with mock.patch.object(config, "CARPETA_DATOS", Path(temporal)):
                seleccion = launcher.Lanzador._leer_seleccion()

        self.assertEqual(seleccion[-5:], (25, 1400, "asistente", True, True))

    def test_timeout_de_conversacion_devuelve_a_standby_sin_transcribir(self):
        oido = voice.Oido.__new__(voice.Oido)
        oido.pausar_escucha = threading.Event()
        oido.bloqueo_audio = threading.Lock()

        def esperar_audio(espera_max=None):
            time.sleep(min(espera_max or 0.005, 0.005))
            return None

        oido.grabar_frase = esperar_audio
        oido.transcribir = mock.Mock()

        resultado = oido.escuchar_continuo(espera_max=0.025)

        self.assertEqual(resultado, "")
        oido.transcribir.assert_not_called()

    def test_intervencion_iniciada_antes_del_timeout_no_se_descarta(self):
        oido = voice.Oido.__new__(voice.Oido)
        oido.pausar_escucha = threading.Event()
        oido.bloqueo_audio = threading.Lock()

        def frase_terminada_despues_del_timeout(espera_max=None):
            time.sleep(0.03)
            return np.ones(8_000, dtype=np.float32)

        oido.grabar_frase = frase_terminada_despues_del_timeout
        oido.transcribir = mock.Mock(return_value="Quiero continuar hablando")

        resultado = oido.escuchar_continuo(espera_max=0.01)

        self.assertEqual(resultado, "Quiero continuar hablando")
        oido.transcribir.assert_called_once()

    def test_interrupcion_corta_tts_y_transcribe_la_intervencion(self):
        class FakeInputStream:
            def __init__(self):
                self.lecturas = 0

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, cantidad):
                self.lecturas += 1
                amplitud = 0.02 if self.lecturas <= 3 else 0
                return np.full(cantidad, amplitud, dtype=np.float32), False

        class FakeSoundDevice:
            def __init__(self):
                self.reproduciendo = True
                self.detenciones = 0
                self.entrada = FakeInputStream()

            def play(self, *_args, **_kwargs):
                self.reproduciendo = True

            def get_stream(self):
                return mock.Mock(active=self.reproduciendo)

            def stop(self):
                self.detenciones += 1
                self.reproduciendo = False

            def InputStream(self, **_kwargs):
                return self.entrada

        oido = voice.Oido.__new__(voice.Oido)
        oido.np = np
        oido.sd = FakeSoundDevice()
        oido.frecuencia = 16_000
        oido.dispositivo = 0
        oido.umbral = 0.001
        oido.microfono_silenciado = threading.Event()
        oido.transcribir = mock.Mock(return_value="Pará, quiero cambiar de tema")

        with (
            mock.patch.object(
                config, "SILENCIO_FIN_INTERVENCION_MS", 500
            ),
            mock.patch.object(
                voice, "_ajustar_nivel_audio", side_effect=lambda audio: audio
            ),
            mock.patch.object(
                oido,
                "_reproducir_con_aec",
                side_effect=audio_aec.AudioAECUnavailable("mocked device"),
            ),
        ):
            resultado = oido.reproducir_interrumpible(
                np.zeros(800, dtype=np.float32), 16_000, None
            )

        self.assertIsInstance(resultado, voice.InterrupcionVoz)
        self.assertEqual(resultado.texto, "Pará, quiero cambiar de tema")
        self.assertEqual(oido.sd.detenciones, 1)
        oido.transcribir.assert_called_once()


if __name__ == "__main__":
    unittest.main()
