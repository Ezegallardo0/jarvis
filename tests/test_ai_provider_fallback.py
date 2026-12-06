"""Tests for sequential, context-preserving free-provider fallback."""
import time
import unittest
from types import SimpleNamespace
from unittest import mock

import ai_provider_runtime
import ai_providers
import config
from brain import Cerebro


def _respuesta(texto):
    mensaje = SimpleNamespace(
        content=texto,
        tool_calls=None,
        model_dump=lambda exclude_none=True: {
            "role": "assistant",
            "content": texto,
        },
    )
    return SimpleNamespace(choices=[SimpleNamespace(message=mensaje)])


class _FakeClient:
    def __init__(self, respuestas):
        self.llamadas = []
        self._respuestas = iter(respuestas)
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._crear)
        )

    def _crear(self, **opciones):
        self.llamadas.append(opciones)
        respuesta = next(self._respuestas)
        if isinstance(respuesta, Exception):
            raise respuesta
        return respuesta


class AIProviderFallbackTests(unittest.TestCase):
    def setUp(self):
        ai_provider_runtime.reiniciar_estados()
        self.config_patcher = mock.patch.multiple(
            config,
            PROVEEDORES_IA_PRIORIDAD=[
                "gemini",
                "openrouter",
                "ollama",
            ],
            PROVEEDORES_IA_GRATIS_CONFIRMADOS=["gemini"],
            PROVEEDOR_IA_ALTERNATIVO="",
        )
        self.config_patcher.start()
        self.addCleanup(self.config_patcher.stop)

    def tearDown(self):
        ai_provider_runtime.reiniciar_estados()

    def _fake_key(self, proveedor):
        return f"{proveedor}-key"

    def test_fallback_preserves_context_once_and_recovers_primary(self):
        principal = _FakeClient(
            [
                ConnectionError("provider unavailable"),
                ConnectionError("provider unavailable"),
                _respuesta("respuesta principal recuperada"),
            ]
        )
        secundario = _FakeClient([_respuesta("respuesta alternativa")])

        def crear_cliente(proveedor, api_key, timeout=30):
            return {"gemini": principal, "openrouter": secundario}[proveedor]

        with (
            mock.patch.object(
                ai_providers, "crear_cliente", side_effect=crear_cliente
            ),
            mock.patch.object(
                Cerebro, "_clave_para_proveedor", side_effect=self._fake_key
            ),
            mock.patch("brain.time.sleep"),
            mock.patch("brain.tools.detencion_solicitada", return_value=False),
            mock.patch(
                "brain.core_engine.procesar_comando_local", return_value=None
            ),
            mock.patch.object(
                Cerebro,
                "_sistema",
                return_value={"role": "system", "content": "test"},
            ),
        ):
            cerebro = Cerebro(provider="gemini", api_key="gemini-key")
            cerebro.historial.append(
                {"role": "user", "content": "contexto previo"}
            )
            primera = cerebro.responder("pregunta original")

            self.assertEqual(primera, "respuesta alternativa")
            self.assertEqual(cerebro.proveedor, "openrouter")
            messages = secundario.llamadas[0]["messages"]
            self.assertEqual(
                sum(
                    item.get("role") == "user"
                    and item.get("content") == "pregunta original"
                    for item in messages
                ),
                1,
            )
            self.assertTrue(
                any(item.get("content") == "contexto previo" for item in messages)
            )

            estado = ai_provider_runtime._STATES["gemini"]
            estado.cooldown_until = time.monotonic() - 1
            estado.probe_in_progress = False
            segunda = cerebro.responder("pregunta siguiente")

        self.assertEqual(segunda, "respuesta principal recuperada")
        self.assertEqual(cerebro.proveedor, "gemini")
        messages = principal.llamadas[-1]["messages"]
        self.assertTrue(
            any(item.get("content") == "pregunta original" for item in messages)
        )
        self.assertTrue(
            any(item.get("content") == "pregunta siguiente" for item in messages)
        )

    def test_all_unavailable_returns_natural_message_without_provider_details(self):
        principal = _FakeClient(
            [
                ConnectionError("Gemini HTTP 503"),
                ConnectionError("Gemini HTTP 503"),
            ]
        )

        with (
            mock.patch.object(
                ai_providers, "crear_cliente", return_value=principal
            ),
            mock.patch.object(
                Cerebro, "_clave_para_proveedor", side_effect=self._fake_key
            ),
            mock.patch.object(ai_provider_runtime, "puede_intentar", return_value=False),
            mock.patch("brain.time.sleep"),
            mock.patch("brain.tools.detencion_solicitada", return_value=False),
            mock.patch(
                "brain.core_engine.procesar_comando_local", return_value=None
            ),
            mock.patch.object(
                Cerebro,
                "_sistema",
                return_value={"role": "system", "content": "test"},
            ),
        ):
            cerebro = Cerebro(provider="gemini", api_key="gemini-key")
            respuesta = cerebro.responder("Explicá cómo se forma una nube.")

        self.assertEqual(
            respuesta,
            "No pude responder en este momento. Probá de nuevo más tarde.",
        )
        self.assertNotIn("Gemini", respuesta)
        self.assertNotIn("503", respuesta)
        self.assertEqual(
            sum(
                item.get("role") == "user"
                and item.get("content") == "Explicá cómo se forma una nube."
                for item in cerebro.historial
            ),
            1,
        )
        self.assertEqual(len(principal.llamadas), 2)

    def test_unconfirmed_cloud_tiers_are_skipped(self):
        openrouter = _FakeClient([_respuesta("respuesta localizable")])
        gemini = _FakeClient([_respuesta("no debe llamarse")])

        with (
            mock.patch.object(
                config, "PROVEEDORES_IA_GRATIS_CONFIRMADOS", []
            ),
            mock.patch.object(
                ai_providers,
                "crear_cliente",
                side_effect=lambda proveedor, api_key, timeout=30: {
                    "gemini": gemini,
                    "openrouter": openrouter,
                }[proveedor],
            ),
            mock.patch.object(
                Cerebro, "_clave_para_proveedor", side_effect=self._fake_key
            ),
            mock.patch("brain.tools.detencion_solicitada", return_value=False),
            mock.patch(
                "brain.core_engine.procesar_comando_local", return_value=None
            ),
            mock.patch.object(
                Cerebro,
                "_sistema",
                return_value={"role": "system", "content": "test"},
            ),
        ):
            cerebro = Cerebro(provider="gemini", api_key="gemini-key")
            respuesta = cerebro.responder("Explicá qué es la fotosíntesis.")

        self.assertEqual(respuesta, "respuesta localizable")
        self.assertEqual(gemini.llamadas, [])
        self.assertEqual(len(openrouter.llamadas), 1)

    def test_paid_groq_model_is_never_authorized_as_free(self):
        self.assertFalse(Cerebro._proveedor_gratuito_autorizado("groq"))

    def test_conversation_summary_never_calls_paid_groq(self):
        groq = _FakeClient([_respuesta("respuesta de pago")])
        openrouter = _FakeClient([_respuesta("resumen")])

        with (
            mock.patch.object(
                config, "PROVEEDORES_IA_GRATIS_CONFIRMADOS", []
            ),
            mock.patch.object(
                ai_providers,
                "crear_cliente",
                side_effect=lambda proveedor, api_key, timeout=30: {
                    "groq": groq,
                    "openrouter": openrouter,
                }[proveedor],
            ),
            mock.patch.object(
                Cerebro, "_clave_para_proveedor", side_effect=self._fake_key
            ),
        ):
            cerebro = Cerebro(provider="groq", api_key="groq-key")
            resumen = cerebro.resumir_conversacion(
                [{"role": "user", "content": "contexto"}]
            )

        self.assertEqual(resumen, "resumen")
        self.assertEqual(groq.llamadas, [])
        self.assertEqual(len(openrouter.llamadas), 1)

    def test_tool_is_not_replayed_after_provider_fails(self):
        llamado = SimpleNamespace(
            id="call-1",
            function=SimpleNamespace(
                name="hora_actual",
                arguments="{}",
            ),
        )
        mensaje = SimpleNamespace(
            content="",
            tool_calls=[llamado],
            model_dump=lambda exclude_none=True: {
                "role": "assistant",
                "content": "",
                "tool_calls": [],
            },
        )
        respuesta_con_herramienta = SimpleNamespace(
            choices=[SimpleNamespace(message=mensaje)]
        )
        principal = _FakeClient(
            [
                respuesta_con_herramienta,
                ConnectionError("provider unavailable"),
                ConnectionError("provider unavailable"),
            ]
        )
        secundario = _FakeClient([_respuesta("no se debe usar")])

        with (
            mock.patch.object(
                ai_providers,
                "crear_cliente",
                side_effect=lambda proveedor, api_key, timeout=30: (
                    principal if proveedor == "gemini" else secundario
                ),
            ),
            mock.patch.object(
                Cerebro, "_clave_para_proveedor", side_effect=self._fake_key
            ),
            mock.patch("brain.time.sleep"),
            mock.patch("brain.tools.detencion_solicitada", return_value=False),
            mock.patch(
                "brain.core_engine.procesar_comando_local", return_value=None
            ),
            mock.patch(
                "brain.core_engine.ejecutar_herramienta",
                return_value="resultado",
            ) as ejecutar,
            mock.patch.object(
                Cerebro,
                "_sistema",
                return_value={"role": "system", "content": "test"},
            ),
        ):
            cerebro = Cerebro(provider="gemini", api_key="gemini-key")
            respuesta = cerebro.responder("Usá la herramienta una vez.")

        self.assertEqual(
            respuesta,
            "No pude responder en este momento. Probá de nuevo más tarde.",
        )
        ejecutar.assert_called_once()
        self.assertEqual(len(secundario.llamadas), 0)

    def test_openrouter_catalog_only_returns_zero_cost_free_model_ids(self):
        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "data": [
                        {
                            "id": "vendor/free:free",
                            "pricing": {
                                "prompt": "0.000000",
                                "completion": "0",
                            },
                            "supported_parameters": ["tools"],
                        },
                        {
                            "id": "vendor/paid:free",
                            "pricing": {"prompt": "0", "completion": "0.01"},
                        },
                        {
                            "id": "vendor/not-free",
                            "pricing": {"prompt": "0", "completion": "0"},
                        },
                    ]
                }

        with mock.patch("httpx.get", return_value=FakeResponse()):
            modelos = ai_providers.actualizar_modelos_openrouter_gratuitos()

        self.assertEqual(
            modelos,
            [
                {
                    "id": "vendor/free:free",
                    "context_length": None,
                    "tools": True,
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
