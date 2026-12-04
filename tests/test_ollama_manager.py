"""Pruebas aisladas de la administración de modelos Ollama."""
import threading
import unittest
from unittest import mock

import config
import ollama_manager


class ClienteOllamaFalso:
    def __init__(self):
        self.modelos = [
            {
                "name": "qwen2.5:3b",
                "size": 1_000,
                "details": {
                    "family": "qwen2",
                    "parameter_size": "3B",
                    "quantization_level": "Q4_K_M",
                    "format": "gguf",
                },
            },
            {"name": "llama3.2:3b", "size": 2_000, "details": {}},
        ]
        self.activos = [{"name": "qwen2.5:3b", "size_vram": 500}]
        self.descargas = []
        self.eliminados = []

    def list(self):
        return {"models": self.modelos}

    def ps(self):
        return {"models": self.activos}

    def show(self, nombre):
        return {
            "details": {"family": "qwen2", "format": "gguf"},
            "capabilities": ["completion"],
        }

    def pull(self, nombre, stream=True):
        yield {"status": "pulling", "completed": 5, "total": 10}
        yield {"status": "verifying", "completed": 10, "total": 10}

    def generate(self, **kwargs):
        self.descargas.append(kwargs)

    def delete(self, nombre):
        self.eliminados.append(nombre)
        return {"status": "success"}


class OllamaManagerTests(unittest.TestCase):
    def setUp(self):
        self.manager = ollama_manager.OllamaManager()
        self.cliente = ClienteOllamaFalso()
        self.manager._client = self.cliente
        self.manager._client_host = config.OLLAMA_HOST

    def test_lista_incluye_detalles_y_estado_de_memoria(self):
        modelos = self.manager.listar_modelos()

        self.assertEqual(modelos[0]["name"], "qwen2.5:3b")
        self.assertEqual(modelos[0]["family"], "qwen2")
        self.assertTrue(modelos[0]["running"])
        self.assertEqual(modelos[0]["size_vram"], 500)
        self.assertFalse(modelos[1]["running"])

    def test_muestra_detalles_y_capacidades_de_modelo_instalado(self):
        detalle = self.manager.obtener_modelo("qwen2.5:3b")

        self.assertEqual(detalle["format"], "gguf")
        self.assertEqual(detalle["capabilities"], ["completion"])

    def test_rechaza_nombre_invalido_antes_de_contactar_ollama(self):
        with mock.patch.object(self.manager, "listar_modelos") as listar:
            with self.assertRaises(ValueError):
                self.manager.obtener_modelo("../modelo")

        listar.assert_not_called()

    def test_descarga_actualiza_progreso_y_finaliza(self):
        job = self.manager.iniciar_descarga("mistral:7b")
        limite = threading.Event()
        for _ in range(100):
            actual = self.manager.obtener_descarga(job["id"])
            if actual["status"] in {"completed", "error"}:
                limite.set()
                break
            threading.Event().wait(0.01)

        self.assertTrue(limite.is_set())
        self.assertEqual(actual["status"], "completed")
        self.assertEqual(actual["completed"], 10)
        self.assertEqual(self.manager._pull_activo, None)

    def test_falla_visible_y_libera_slot_si_pull_lanza_error(self):
        self.cliente.pull = mock.Mock(side_effect=RuntimeError("servidor detenido"))
        job = {"id": "test", "model": "mistral:7b"}
        self.manager._jobs[job["id"]] = {
            **job, "status": "queued", "completed": 0, "total": 0, "error": ""
        }
        self.manager._pull_activo = job["id"]

        self.manager._descargar(job["id"], job["model"])
        resultado = self.manager.obtener_descarga(job["id"])

        self.assertEqual(resultado["status"], "error")
        self.assertIn("servidor detenido", resultado["error"])
        self.assertIsNone(self.manager._pull_activo)

    def test_no_elimina_modelo_conversacional_seleccionado(self):
        with mock.patch.object(config, "MODELO", "llama3.2:3b"):
            with self.assertRaisesRegex(ValueError, "seleccionado"):
                self.manager.eliminar_modelo("llama3.2:3b")

        self.assertEqual(self.cliente.eliminados, [])

    def test_no_elimina_modelo_cargado_en_memoria(self):
        with mock.patch.object(config, "MODELO", "llama3.2:3b"):
            with self.assertRaisesRegex(ValueError, "está en memoria"):
                self.manager.eliminar_modelo("qwen2.5:3b")

        self.assertEqual(self.cliente.eliminados, [])

    def test_elimina_modelo_instalado_no_seleccionado(self):
        with mock.patch.object(config, "MODELO", "qwen2.5:3b"):
            resultado = self.manager.eliminar_modelo("llama3.2:3b")

        self.assertEqual(resultado["status"], "success")
        self.assertEqual(self.cliente.eliminados, ["llama3.2:3b"])

    def test_descarga_de_memoria_solo_modelo_cargado(self):
        resultado = self.manager.descargar_de_memoria("qwen2.5:3b")

        self.assertTrue(resultado["unloaded"])
        self.assertEqual(self.cliente.descargas[0]["keep_alive"], 0)
        with self.assertRaisesRegex(ValueError, "no está cargado"):
            self.manager.descargar_de_memoria("llama3.2:3b")


if __name__ == "__main__":
    unittest.main()
