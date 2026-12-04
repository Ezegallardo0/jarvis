"""Pruebas de persistencia e historial de conversaciones."""
import tempfile
import unittest
from pathlib import Path

import chat_system


class ChatStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = chat_system.ChatStore(Path(self.tmp.name) / "chats.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_crear_guardar_recuperar_buscar_renombrar_y_eliminar(self):
        chat = self.store.crear()
        chat_id = chat["id"]
        self.store.agregar_mensaje(chat_id, "user", "Estoy trabajando con SQLite")
        self.store.agregar_mensaje(chat_id, "assistant", "Perfecto, sigamos con SQLite.")

        store_reiniciado = chat_system.ChatStore(self.store.db_path)
        recuperado = store_reiniciado.obtener(chat_id)
        self.assertEqual(recuperado["titulo"], "Estoy trabajando con SQLite")
        self.assertEqual(
            [mensaje["rol"] for mensaje in recuperado["mensajes"]],
            ["user", "assistant"],
        )
        self.assertEqual(len(store_reiniciado.listar("sigamos con SQLite")), 1)

        renombrado = store_reiniciado.renombrar(chat_id, "Persistencia JARVIS")
        self.assertEqual(renombrado["titulo"], "Persistencia JARVIS")
        self.assertTrue(store_reiniciado.eliminar(chat_id))
        self.assertIsNone(store_reiniciado.obtener(chat_id))

    def test_contexto_y_resumen_persistente_conservan_mensajes_recientes(self):
        chat = self.store.crear()
        for indice in range(56):
            self.store.agregar_mensaje(chat["id"], "user", f"Pregunta {indice}")
        pendiente = self.store.resumen_pendiente(chat["id"])
        self.assertIsNotNone(pendiente)
        self.assertEqual(pendiente["mensajes"][0]["content"], "Pregunta 0")
        self.store.guardar_resumen(chat["id"], "Hablamos de preguntas previas.", pendiente["hasta"])

        contexto = self.store.contexto(chat["id"])
        self.assertEqual(contexto["resumen"], "Hablamos de preguntas previas.")
        self.assertEqual(
            contexto["mensajes"][-1]["content"],
            "Pregunta 55",
        )
        self.assertEqual(len(contexto["mensajes"]), 16)

    def test_actividad_de_chat_se_actualiza_con_precision_menor_a_un_segundo(self):
        chat = self.store.crear()
        actualizado = self.store.agregar_mensaje(chat["id"], "user", "Hola")

        self.assertGreater(
            self.store.obtener(chat["id"])["updated_at"],
            chat["updated_at"],
        )
        self.assertEqual(actualizado["contenido"], "Hola")

    def test_adjuntos_se_asocian_al_mensaje_y_sobreviven_a_reiniciar(self):
        chat = self.store.crear()
        mensaje = self.store.agregar_mensaje(chat["id"], "user", "¿Qué aparece?")
        esperado = [{
            "nombre": "captura.png",
            "archivo": "adjunto_0123456789abcdef_captura.png",
            "tipo_mime": "image/png",
            "tamano_bytes": 128,
        }]

        self.store.agregar_adjuntos(chat["id"], mensaje["id"], esperado)
        recuperado = chat_system.ChatStore(self.store.db_path).obtener(chat["id"])

        self.assertEqual(recuperado["mensajes"][0]["adjuntos"], esperado)
        self.assertEqual(
            self.store.obtener_adjunto(esperado[0]["archivo"]),
            esperado[0],
        )

    def test_adjuntos_rechazan_rutas_y_mensajes_de_otro_chat(self):
        chat = self.store.crear()
        otro_chat = self.store.crear()
        mensaje = self.store.agregar_mensaje(chat["id"], "user", "Imagen")
        metadatos = [{
            "nombre": "captura.png",
            "archivo": "..\\fuera.png",
            "tipo_mime": "image/png",
            "tamano_bytes": 128,
        }]

        with self.assertRaises(ValueError):
            self.store.agregar_adjuntos(chat["id"], mensaje["id"], metadatos)
        with self.assertRaises(ValueError):
            self.store.agregar_adjuntos(
                otro_chat["id"],
                mensaje["id"],
                [{
                    **metadatos[0],
                    "archivo": "adjunto_0123456789abcdef_captura.png",
                }],
            )


if __name__ == "__main__":
    unittest.main()
