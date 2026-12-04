"""Pruebas del sistema persistente de agentes."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agent_system
import config


class AgentSystemTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.patch_data = mock.patch.object(config, "CARPETA_DATOS", self.base)
        self.patch_data.start()
        self.store = agent_system.AgentStore(self.base / "agents.db")

    def tearDown(self):
        self.patch_data.stop()
        self.tmp.cleanup()

    def test_integrados_persisten_y_agente_personalizado_se_rehusa_eliminar(self):
        agentes = self.store.listar()
        ids = {agente["id"] for agente in agentes}
        self.assertIn("jarvis-conversacion", ids)
        self.assertIn("jarvis-investigacion", ids)

        custom = self.store.crear(
            "Investigador Fenixia",
            "investigacion",
            descripcion="Investiga documentos locales",
            instruccion="Citar fuentes",
        )
        reloaded = agent_system.AgentStore(self.store.db_path)
        self.assertEqual(reloaded.obtener(custom["id"])["nombre"], "Investigador Fenixia")

        with self.assertRaises(ValueError):
            reloaded.eliminar("jarvis-investigacion")
        self.assertTrue(reloaded.eliminar(custom["id"]))
        self.assertIsNone(reloaded.obtener(custom["id"]))

    def test_historial_de_ejecucion_registra_exito_y_error(self):
        ejecucion = self.store.iniciar_ejecucion(
            "jarvis-investigacion", "Buscar documentación"
        )
        self.store.finalizar_ejecucion(
            ejecucion["id"], resultado="Encontré dos fuentes verificables."
        )
        historia = self.store.historial()
        self.assertEqual(historia[0]["estado"], "completada")
        self.assertIn("dos fuentes", historia[0]["resultado"])

        fallida = self.store.iniciar_ejecucion(
            "jarvis-automatizacion", "Acción bloqueada"
        )
        self.store.finalizar_ejecucion(
            fallida["id"], error="Faltó confirmación"
        )
        historia = self.store.historial()
        self.assertEqual(historia[0]["estado"], "fallida")
        self.assertEqual(historia[0]["error"], "Faltó confirmación")


if __name__ == "__main__":
    unittest.main()
