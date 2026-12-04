import tempfile
import unittest
from pathlib import Path
from unittest import mock

import chat_system
import config
import file_intelligence
import ui


class AdjuntosHudTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.store = chat_system.ChatStore(self.base / "chats.db")
        self.chat = self.store.crear("Imágenes")

    def tearDown(self):
        self.tmp.cleanup()

    def test_imagen_guardada_se_lee_solo_si_esta_asociada_a_un_chat(self):
        archivo = "adjunto_0123456789abcdef_captura.png"
        contenido = b"contenido de imagen"
        mensaje = self.store.agregar_mensaje(
            self.chat["id"], "user", "Mirá esto"
        )
        self.store.agregar_adjuntos(
            self.chat["id"],
            mensaje["id"],
            [{
                "nombre": "captura.png",
                "archivo": archivo,
                "tipo_mime": "image/png",
                "tamano_bytes": len(contenido),
            }],
        )
        carpeta = self.base / "adjuntos"
        carpeta.mkdir()
        (carpeta / archivo).write_bytes(contenido)

        adjunto, datos = ui.cargar_imagen_adjunto(
            self.store, carpeta, archivo
        )

        self.assertEqual(adjunto["nombre"], "captura.png")
        self.assertEqual(datos, contenido)
        self.assertIsNone(
            ui.cargar_imagen_adjunto(
                self.store, carpeta, "no-asociado.png"
            )
        )
        self.assertIsNone(
            ui.cargar_imagen_adjunto(
                self.store, carpeta, "..\\fuera.png"
            )
        )

    def test_imagen_no_se_sirve_desde_enlace_simbolico(self):
        archivo = "adjunto_0123456789abcdef_captura.png"
        mensaje = self.store.agregar_mensaje(
            self.chat["id"], "user", "Mirá esto"
        )
        self.store.agregar_adjuntos(
            self.chat["id"],
            mensaje["id"],
            [{
                "nombre": "captura.png",
                "archivo": archivo,
                "tipo_mime": "image/png",
                "tamano_bytes": 1,
            }],
        )
        carpeta = self.base / "adjuntos"
        carpeta.mkdir()
        objetivo = self.base / "externo.png"
        objetivo.write_bytes(b"x")
        try:
            (carpeta / archivo).symlink_to(objetivo)
        except (OSError, NotImplementedError):
            self.skipTest("El sistema no permite crear enlaces simbólicos en esta sesión.")

        self.assertIsNone(
            ui.cargar_imagen_adjunto(self.store, carpeta, archivo)
        )

    def test_ollama_remoto_no_recibe_bytes_de_imagen(self):
        with mock.patch.object(
            config, "OLLAMA_HOST", "http://192.0.2.10:11434"
        ):
            self.assertFalse(file_intelligence.ollama_es_local())
            with self.assertRaises(file_intelligence.FormatoNoCompatible) as error:
                file_intelligence.analizar_imagen(b"no se debe enviar")
        self.assertIn("no envié la imagen", str(error.exception).lower())

    def test_politica_indica_proveedor_y_destino_de_ollama(self):
        with (
            mock.patch.object(config, "PROVEEDOR_IA", "openai"),
            mock.patch.object(
                config, "PROVEEDOR_IA_ALTERNATIVO", "ollama"
            ),
            mock.patch.object(
                config, "OLLAMA_HOST", "http://localhost:11434"
            ),
        ):
            politica = ui.politica_privacidad_adjuntos()

        self.assertEqual(politica["nombre_proveedor"], "OpenAI")
        self.assertEqual(politica["nombre_alternativa"], "Ollama local")
        self.assertTrue(politica["ollama_local"])
        self.assertEqual(politica["modelo_vision"], config.MODELO_VISION)


if __name__ == "__main__":
    unittest.main()
