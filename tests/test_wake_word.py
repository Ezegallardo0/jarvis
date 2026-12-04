import hashlib
import io
import json
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import config
import voice
import wake_word


class WakeWordTests(unittest.TestCase):
    def test_only_jarvis_keyword_activates(self):
        self.assertTrue(wake_word.resultado_es_jarvis('{"keyword":"JARVIS"}'))
        self.assertTrue(wake_word.resultado_es_jarvis("jarvis"))
        self.assertFalse(wake_word.resultado_es_jarvis('{"keyword":"OTHER"}'))
        self.assertFalse(wake_word.resultado_es_jarvis(""))

    def test_keyword_is_generated_from_english_phone_lexicon(self):
        keywords = wake_word._generar_keywords(
            "JARVIS JH AA R V IH S\nJARVIS(2) JH AA R V IH S"
        )

        self.assertEqual(keywords, "JH AA R V IH S :1.0 #0.55 @JARVIS\n")

    def test_model_requires_official_install_manifest_and_components(self):
        with tempfile.TemporaryDirectory() as temporal:
            carpeta = Path(temporal)
            (carpeta / "install_manifest.json").write_text(
                json.dumps({"archive_sha256": wake_word.MODEL_ARCHIVE_SHA256}),
                encoding="utf-8",
            )
            for nombre in wake_word.MODEL_FILES.values():
                (carpeta / nombre).touch()
            (carpeta / "keywords.txt").touch()

            self.assertTrue(wake_word.modelo_instalado(carpeta))
            (carpeta / "keywords.txt").unlink()
            self.assertFalse(wake_word.modelo_instalado(carpeta))
            (carpeta / "install_manifest.json").write_text("[]", encoding="utf-8")
            self.assertFalse(wake_word.modelo_instalado(carpeta))

    def test_installer_verifies_archive_and_extracts_only_model_components(self):
        archivo = io.BytesIO()
        with tarfile.open(fileobj=archivo, mode="w:bz2") as paquete:
            for nombre in sorted(wake_word._ARCHIVE_FILES):
                contenido = (
                    b"JARVIS JH AA R V IH S\n"
                    if nombre == "en.phone"
                    else b"model-component\n"
                )
                miembro = tarfile.TarInfo(f"{wake_word.MODEL_NAME}/{nombre}")
                miembro.size = len(contenido)
                paquete.addfile(miembro, io.BytesIO(contenido))
        datos = archivo.getvalue()
        digest = hashlib.sha256(datos).hexdigest()

        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "keyword-model"
            with (
                mock.patch.object(config, "WAKE_WORD_MODEL_DIR", destino),
                mock.patch.object(wake_word, "MODEL_ARCHIVE_SIZE", len(datos)),
                mock.patch.object(wake_word, "MODEL_ARCHIVE_SHA256", digest),
                mock.patch.object(
                    wake_word, "urlopen", return_value=io.BytesIO(datos)
                ),
            ):
                instalacion = wake_word.descargar_modelo()
                self.assertTrue(wake_word.modelo_instalado(destino))
                archivos_instalados = {ruta.name for ruta in destino.iterdir()}
            self.assertEqual(instalacion, destino)
            self.assertEqual(
                archivos_instalados,
                set(wake_word._ARCHIVE_FILES)
                | {"keywords.txt", "install_manifest.json"},
            )

    def test_model_extractor_rejects_parent_directory_paths(self):
        with tempfile.TemporaryDirectory() as temporal:
            archivo = Path(temporal) / "unsafe.tar.bz2"
            with tarfile.open(archivo, mode="w:bz2") as paquete:
                miembro = tarfile.TarInfo(
                    f"{wake_word.MODEL_NAME}/../../outside.txt"
                )
                miembro.size = 0
                paquete.addfile(miembro, io.BytesIO())

            with self.assertRaises(wake_word.WakeWordError):
                wake_word._extraer_modelo(archivo, Path(temporal) / "install")

    def test_installer_rejects_archive_with_wrong_hash(self):
        datos = b"untrusted model archive"
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "keyword-model"
            with (
                mock.patch.object(config, "WAKE_WORD_MODEL_DIR", destino),
                mock.patch.object(wake_word, "MODEL_ARCHIVE_SIZE", len(datos)),
                mock.patch.object(wake_word, "MODEL_ARCHIVE_SHA256", "0" * 64),
                mock.patch.object(
                    wake_word, "urlopen", return_value=io.BytesIO(datos)
                ),
            ):
                with self.assertRaises(wake_word.WakeWordError):
                    wake_word.descargar_modelo()

            self.assertFalse(destino.exists())

    def test_wake_word_activation_does_not_transcribe_or_create_a_command(self):
        class FakeInputStream:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, cantidad):
                return np.zeros((cantidad, 1), dtype=np.float32), False

        class FakeSoundDevice:
            def InputStream(self, **_kwargs):
                return FakeInputStream()

        class FakeSpotter:
            def __init__(self):
                self.leidos = 0
                self.ready = False
                self.reset = mock.Mock()

            def create_stream(self):
                return object()

            def accept_waveform(self, *_args):
                self.ready = True

            def is_ready(self, _stream):
                return self.ready

            def decode_stream(self, _stream):
                self.ready = False

            def get_result(self, _stream):
                self.leidos += 1
                return (
                    '{"keyword":"JARVIS"}'
                    if self.leidos == 2
                    else ""
                )

            def reset_stream(self, stream):
                self.reset(stream)

        oido = voice.Oido.__new__(voice.Oido)
        oido.np = np
        oido.sd = FakeSoundDevice()
        oido.frecuencia = 16000
        oido.dispositivo = 0
        oido.pausar_escucha = threading.Event()
        oido.bloqueo_audio = threading.Lock()
        oido.transcribir = mock.Mock()
        spotter = FakeSpotter()

        with (
            mock.patch.object(config, "ACTIVACION_WAKE_WORD", True),
            mock.patch.object(wake_word, "obtener_spotter", return_value=spotter),
        ):
            resultado = oido.esperar_activacion()

        self.assertEqual(resultado, "")
        self.assertEqual(spotter.leidos, 2)
        spotter.reset.assert_called_once()
        oido.transcribir.assert_not_called()

    def test_clap_while_wake_word_mode_only_opens_listening(self):
        class FakeInputStream:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self, cantidad):
                return np.zeros((cantidad, 1), dtype=np.float32), False

        class FakeSoundDevice:
            def InputStream(self, **_kwargs):
                return FakeInputStream()

        spotter = mock.Mock()
        spotter.create_stream.return_value = object()
        spotter.is_ready.return_value = False
        oido = voice.Oido.__new__(voice.Oido)
        oido.np = np
        oido.sd = FakeSoundDevice()
        oido.frecuencia = 16000
        oido.dispositivo = 0
        oido.pausar_escucha = threading.Event()
        oido.bloqueo_audio = threading.Lock()
        oido.transcribir = mock.Mock()

        with (
            mock.patch.object(config, "ACTIVACION_WAKE_WORD", True),
            mock.patch.object(config, "ACTIVACION_APLAUSO", True),
            mock.patch.object(wake_word, "obtener_spotter", return_value=spotter),
            mock.patch.object(voice, "es_aplauso", return_value=True),
        ):
            resultado = oido.esperar_activacion()

        self.assertEqual(resultado, "")
        spotter.reset_stream.assert_called_once()
        oido.transcribir.assert_not_called()

    def test_close_releases_wake_word_model(self):
        oido = voice.Oido.__new__(voice.Oido)
        oido.pausar_escucha = threading.Event()
        oido._audio_transcripcion_stream = object()
        oido._texto_transcripcion_stream = "texto"
        reconocedor = oido.reconocedor = mock.Mock()
        oido._aec = object()

        with mock.patch.object(wake_word, "cerrar_spotter") as cerrar_spotter:
            oido.cerrar()

        cerrar_spotter.assert_called_once()
        reconocedor.close.assert_called_once()
        self.assertIsNone(oido._aec)
        self.assertIsNone(oido.reconocedor)


if __name__ == "__main__":
    unittest.main()
