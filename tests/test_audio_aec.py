import unittest
import threading
from unittest import mock

import numpy as np

import audio_aec
import config
import voice


class AudioAECTests(unittest.TestCase):
    def test_speex_reduce_echo_with_known_playback_reference(self):
        rng = np.random.default_rng(42)
        referencia = rng.normal(0, 0.08, audio_aec.FRAME_SIZE * 300).astype(
            np.float32
        )
        microfono = np.concatenate(
            (np.zeros(audio_aec.FRAME_SIZE, dtype=np.float32), referencia[:-160])
        )
        cancelador = audio_aec.AcousticEchoCanceller()
        salida = []

        for inicio in range(0, len(referencia), audio_aec.FRAME_SIZE):
            salida.append(
                cancelador.process(
                    microfono[inicio : inicio + audio_aec.FRAME_SIZE],
                    referencia[inicio : inicio + audio_aec.FRAME_SIZE],
                )
            )

        eco = microfono[150 * audio_aec.FRAME_SIZE :]
        residual = np.concatenate(salida)[150 * audio_aec.FRAME_SIZE :]
        relacion = np.sqrt(np.mean(residual**2)) / np.sqrt(np.mean(eco**2))
        self.assertLess(relacion, 0.1)

    def test_adapter_requires_exact_10ms_frames(self):
        backend = mock.Mock()
        cancelador = audio_aec.AcousticEchoCanceller(backend=backend)

        with self.assertRaises(ValueError):
            cancelador.process(np.zeros(80), np.zeros(80))
        backend.cancel_echo.assert_not_called()

    def test_full_duplex_interruption_cancels_output_and_transcribes_once(self):
        class FakeCallbackStop(Exception):
            pass

        class FakeCallbackAbort(Exception):
            pass

        class FakeAEC:
            def __init__(self):
                self.references = []

            def process(self, near_end, far_end):
                self.references.append(far_end.copy())
                return near_end.copy()

        class FakeStream:
            def __init__(self, callback):
                self.callback = callback
                self.outputs = []
                self.active = False
                self.closed = False
                self.frames = [
                    np.full(audio_aec.FRAME_SIZE, 0.02, dtype=np.float32)
                    for _ in range(3)
                ] + [
                    np.zeros(audio_aec.FRAME_SIZE, dtype=np.float32)
                    for _ in range(4)
                ]

            def start(self):
                self.active = True
                for entrada in self.frames:
                    salida = np.zeros((audio_aec.FRAME_SIZE, 1), dtype=np.float32)
                    try:
                        self.callback(
                            entrada.reshape(-1, 1),
                            salida,
                            audio_aec.FRAME_SIZE,
                            None,
                            None,
                        )
                    except FakeCallbackStop:
                        self.outputs.append(salida.copy())
                        break
                    self.outputs.append(salida.copy())
                self.active = False

            def stop(self):
                self.active = False

            def close(self, ignore_errors=True):
                self.closed = True

        class FakeSoundDevice:
            PortAudioError = OSError
            CallbackStop = FakeCallbackStop
            CallbackAbort = FakeCallbackAbort

            def __init__(self):
                self.stream = None

            def Stream(self, **kwargs):
                self.stream = FakeStream(kwargs["callback"])
                return self.stream

        oido = voice.Oido.__new__(voice.Oido)
        oido.np = np
        oido.sd = FakeSoundDevice()
        oido.dispositivo = 0
        oido.umbral = 0.001
        oido.microfono_silenciado = threading.Event()
        oido._aec = FakeAEC()
        oido.transcribir = mock.Mock(return_value="Quiero interrumpir")
        interrupcion = mock.Mock()
        oido.on_interruption = interrupcion

        with (
            mock.patch.object(config, "SILENCIO_FIN_INTERVENCION_MS", 40),
            mock.patch.object(voice, "_ajustar_nivel_audio", side_effect=lambda x: x),
        ):
            resultado = oido._reproducir_con_aec(
                np.ones(8000, dtype=np.float32) * 0.1, 16000, None
            )

        self.assertIsInstance(resultado, voice.InterrupcionVoz)
        self.assertEqual(resultado.texto, "Quiero interrumpir")
        oido.transcribir.assert_called_once()
        interrupcion.assert_called_once()
        self.assertEqual(len(oido._aec.references), 7)
        self.assertTrue(np.all(oido.sd.stream.outputs[2] == 0))
        self.assertTrue(oido.sd.stream.closed)


if __name__ == "__main__":
    unittest.main()
