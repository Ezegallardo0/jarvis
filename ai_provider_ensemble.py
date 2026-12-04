"""Selección de proveedores habilitados para el modo ensemble."""
import config

from ai_provider_config import PROVEEDORES, PROVEEDORES_IA_GRATUITOS


def proveedores_configurados(obtener_clave_fn):
    """Devuelve proveedores con API key disponible en orden de prioridad."""
    principal = config.PROVEEDOR_IA
    orden = [principal] + [p for p in PROVEEDORES_IA_GRATUITOS if p != principal]
    resultado = []
    for codigo in orden:
        if codigo not in PROVEEDORES or codigo not in PROVEEDORES_IA_GRATUITOS:
            continue
        if (
            PROVEEDORES[codigo].requiere_confirmacion_gratuita
            and codigo not in config.PROVEEDORES_IA_GRATIS_CONFIRMADOS
        ):
            continue
        try:
            clave = obtener_clave_fn(codigo)
        except Exception:
            clave = ""
        if clave:
            resultado.append(codigo)
    return resultado


def ensemble_activo(obtener_clave_fn):
    """Devuelve si corresponde activar ensemble y los proveedores disponibles."""
    modo = getattr(config, "MODO_ENSEMBLE", "auto").lower()
    if modo != "on":
        return False, []
    activos = proveedores_configurados(obtener_clave_fn)
    return len(activos) >= 2, activos
