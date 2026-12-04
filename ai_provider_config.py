"""Catálogo y configuración de proveedores de IA."""
from dataclasses import dataclass

import config


@dataclass(frozen=True)
class Proveedor:
    nombre: str
    variable_entorno: str
    atributo_modelo: str
    base_url: str | None = None
    limite_tokens: str = "max_completion_tokens"
    streaming_texto: bool = True
    free_tier: bool = False
    requiere_confirmacion_gratuita: bool = False
    herramientas: bool = True


PROVEEDORES = {
    "gemini": Proveedor(
        "Gemini",
        "GEMINI_API_KEY",
        "MODELO_GEMINI",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "max_tokens",
        free_tier=True,
        requiere_confirmacion_gratuita=True,
    ),
    "openai": Proveedor(
        "OpenAI",
        "OPENAI_API_KEY",
        "MODELO_OPENAI",
    ),
    "groq": Proveedor(
        "Groq",
        "GROQ_API_KEY",
        "MODELO_GROQ_API",
        "https://api.groq.com/openai/v1",
        "max_tokens",
        free_tier=True,
        requiere_confirmacion_gratuita=True,
    ),
    "openrouter": Proveedor(
        "OpenRouter Free",
        "OPENROUTER_API_KEY",
        "MODELO_OPENROUTER",
        "https://openrouter.ai/api/v1",
        "max_tokens",
        free_tier=True,
    ),
    "cloudflare": Proveedor(
        "Cloudflare Workers AI",
        "CLOUDFLARE_API_KEY",
        "MODELO_CLOUDFLARE",
        limite_tokens="max_tokens",
        streaming_texto=False,
    ),
    "cursor": Proveedor(
        "Cursor",
        "CURSOR_API_KEY",
        "MODELO_CURSOR",
        "https://api.cursor.sh/v1",
        "max_tokens",
    ),
}

PROVEEDORES_IA_GRATUITOS = ("gemini", "groq", "openrouter")
PROVEEDORES_IA_CONFIRMACION_GRATUITA = ("gemini", "groq")
PROVEEDORES_IA_PRIORIZABLES = (*PROVEEDORES_IA_GRATUITOS, "ollama")


def obtener_modelo(proveedor):
    especificacion = PROVEEDORES.get(proveedor)
    if especificacion is None:
        raise ValueError(f"Proveedor de IA no válido: {proveedor}")
    return getattr(config, especificacion.atributo_modelo)


def soporta_streaming_texto(proveedor):
    """Indica si el adaptador implementa streaming de texto para este proveedor."""
    especificacion = PROVEEDORES.get(proveedor)
    return bool(especificacion and especificacion.streaming_texto)
