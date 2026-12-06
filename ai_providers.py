"""Punto de entrada para configurar y usar proveedores de chat."""
import config
from ai_provider_cloudflare import CloudflareClient, _CloudflareCompletions
from ai_provider_config import (
    PROVEEDORES,
    Proveedor,
    obtener_modelo,
    soporta_streaming_texto,
)
from ai_provider_ensemble import ensemble_activo, proveedores_configurados
from ai_provider_errors import formatear_error_publico


def crear_cliente(proveedor, api_key, timeout=30):
    especificacion = PROVEEDORES.get(proveedor)
    if especificacion is None:
        raise ValueError(f"Proveedor de IA no válido: {proveedor}")
    if not api_key:
        raise ValueError(f"Falta la API key de {especificacion.nombre}.")

    if proveedor == "cloudflare":
        account_id = config.CLOUDFLARE_ACCOUNT_ID.strip()
        if not account_id:
            raise ValueError("Configurá el Account ID de Cloudflare en Conexiones.")
        return CloudflareClient(account_id, api_key, timeout=timeout)

    from openai import OpenAI

    opciones = {
        "api_key": api_key,
        "timeout": timeout,
        "max_retries": 0,
    }
    if especificacion.base_url:
        opciones["base_url"] = especificacion.base_url
    return OpenAI(**opciones)


def crear_opciones_solicitud(proveedor, modelo, mensajes, herramientas=None):
    especificacion = PROVEEDORES.get(proveedor)
    if especificacion is None:
        raise ValueError(f"Proveedor de IA no válido: {proveedor}")
    opciones = {
        "model": modelo,
        "messages": mensajes,
        especificacion.limite_tokens: 400,
    }
    if herramientas is not None:
        opciones["tools"] = herramientas
        opciones["tool_choice"] = "auto"
        if proveedor == "openrouter":
            opciones["provider"] = {"require_parameters": True}
    return opciones


def probar_conexion(proveedor, api_key, modelo=None, timeout=15):
    """Envía un prompt fijo y acotado; devuelve solo latencia, nunca la respuesta."""
    import time

    cliente = crear_cliente(proveedor, api_key, timeout=timeout)
    modelo = modelo or obtener_modelo(proveedor)
    especificacion = PROVEEDORES[proveedor]
    opciones = {
        "model": modelo,
        "messages": [{"role": "user", "content": "Respondé solo: OK"}],
        especificacion.limite_tokens: 8,
        "timeout": timeout,
    }
    inicio = time.perf_counter()
    cliente.chat.completions.create(**opciones)
    return round((time.perf_counter() - inicio) * 1000)


def error_publico(proveedor, error, api_key=None):
    """Resume un error del proveedor y su causa sin exponer credenciales."""
    return formatear_error_publico(proveedor, error, api_key)


def catalogo_proveedores():
    """Describe proveedores configurables sin confundir credenciales con conexión."""
    catalogo = [
        {
            "id": "ollama",
            "nombre": "Ollama",
            "tipo": "local",
            "requiere_api_key": False,
            "streaming_texto": True,
            "herramientas": True,
        }
    ]
    catalogo.extend(
        {
            "id": codigo,
            "nombre": proveedor.nombre,
            "tipo": "cloud",
            "requiere_api_key": True,
            "streaming_texto": proveedor.streaming_texto,
            "herramientas": proveedor.herramientas,
            "free_tier": proveedor.free_tier,
            "requiere_confirmacion_gratuita": proveedor.requiere_confirmacion_gratuita,
        }
        for codigo, proveedor in PROVEEDORES.items()
    )
    return catalogo


def actualizar_modelos_openrouter_gratuitos(timeout=10):
    """Fetch only zero-priced OpenRouter model variants; never returns paid IDs."""
    from decimal import Decimal, InvalidOperation

    import httpx

    respuesta = httpx.get(
        "https://openrouter.ai/api/v1/models?output_modalities=text",
        timeout=httpx.Timeout(timeout, connect=min(timeout, 5)),
    )
    respuesta.raise_for_status()
    datos = respuesta.json()
    modelos = []
    for modelo in datos.get("data", []):
        identificador = str(modelo.get("id") or "")
        precios = modelo.get("pricing") or {}
        if not identificador.endswith(":free"):
            continue
        try:
            precio_entrada = Decimal(str(precios["prompt"]))
            precio_salida = Decimal(str(precios["completion"]))
        except (KeyError, InvalidOperation, TypeError, ValueError):
            continue
        if precio_entrada != 0 or precio_salida != 0:
            continue
        modelos.append(
            {
                "id": identificador,
                "context_length": modelo.get("context_length"),
                "tools": "tools" in (modelo.get("supported_parameters") or []),
            }
        )
    modelos.sort(key=lambda item: (not item["tools"], item["id"]))
    return modelos
