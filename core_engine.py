"""Reconocimiento determinista de comandos locales antes de consultar una IA."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import json
import re
import threading
import unicodedata
from pathlib import Path
from uuid import uuid4

import tools


_SOLICITUD_ACTUAL = ContextVar("jarvis_solicitud_actual", default=None)
_EJECUCIONES_LOCK = threading.Lock()
_EJECUCIONES = set()


@dataclass(frozen=True)
class ResultadoLocal:
    intencion: str
    respuesta: str


@contextmanager
def contexto_solicitud(solicitud_id, origen, texto, chat_id=None):
    contexto = {
        "solicitud_id": str(solicitud_id),
        "origen": str(origen),
        "texto": str(texto),
        "chat_id": chat_id,
    }
    token = _SOLICITUD_ACTUAL.set(contexto)
    try:
        yield contexto
    finally:
        _SOLICITUD_ACTUAL.reset(token)


def solicitud_actual():
    return _SOLICITUD_ACTUAL.get()


def _es_acknowledgment(texto):
    normalizado = _normalizar(texto).strip(" \t\r\n.,!?¿¡")
    return normalizado in {
        "ok",
        "okay",
        "si",
        "sí",
        "dale",
        "gracias",
        "listo",
        "joya",
        "perfecto",
        "entendido",
    }


def _es_orden_explicita(texto):
    normalizado = _normalizar(texto)
    return bool(
        re.search(
            r"\b(?:abr\w*|lanz\w*|inici\w*|busc\w*|reproduc\w*|"
            r"escrib\w*|cre\w*|guard\w*|edit\w*|borr\w*|elimin\w*|"
            r"mov\w*|copi\w*|peg\w*|envi\w*|public\w*|descarg\w*|"
            r"instal\w*|desinstal\w*|cerr\w*|minimiz\w*|maximiz\w*|"
            r"hac[eé]\s+clic|clicke\w*|puls\w*|presion\w*|seleccion\w*|"
            r"naveg\w*|toc\w*|redact\w*|analiz\w*|revis\w*|consulta\w*|"
            r"consultame|decime|mostrame|informame|recordame|recuerdame|"
            r"subi|subime|baja|bajame|silencia)\b",
            normalizado,
        )
    )


def _argumento_mencionado(texto, args):
    texto = _normalizar(texto)
    for valor in args.values():
        if not isinstance(valor, str) or not valor.strip():
            continue
        objetivo = _normalizar(valor).strip()
        if len(objetivo) >= 3 and objetivo in texto:
            return True
        for alias, nombre in tools.ALIAS_APPS.items():
            if _normalizar(nombre) == objetivo and _normalizar(alias) in texto:
                return True
    return False


def _texto_diagnostico(texto):
    texto = str(texto)
    if re.search(r"\b(?:api[\s_-]?key|token|password|contrase(?:ñ|n)a|clave)\b", texto, re.I):
        texto = "[contenido potencialmente sensible omitido]"
    return re.sub(
        r"\b(?:sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{20,})\b",
        "[secreto omitido]",
        texto,
    )


def registrar_mensaje(solicitud_id, origen, texto, estado):
    """Escribe diagnóstico acotado sin volcar credenciales del mensaje."""
    texto = _texto_diagnostico(texto)
    print(
        f"[mensaje] id={solicitud_id} origen={origen} estado={estado} "
        f"transcripcion={texto[:240]!r}"
    )


def ejecutar_herramienta(
    nombre,
    argumentos,
    razon="",
    *,
    confirmacion_previa=False,
    intencion_determinista=False,
):
    """Valida la petición actual antes de pasarla al ejecutor de herramientas."""
    contexto = _SOLICITUD_ACTUAL.get()
    if contexto is None:
        print(f"[herramienta] Bloqueada {nombre}: no hay solicitud activa.")
        return "No ejecuté la herramienta porque no está vinculada a un mensaje actual."

    solicitud_id = contexto["solicitud_id"]
    texto = contexto["texto"]
    herramienta = tools.HERRAMIENTAS.get(nombre)
    if herramienta is None:
        print(
            f"[herramienta] id={solicitud_id} herramienta={nombre} "
            "rechazada=desconocida"
        )
        return f"Herramienta desconocida: {nombre}"

    if not isinstance(argumentos, dict):
        return f"No ejecuté {nombre}: los argumentos deben ser un objeto."
    error_argumentos = tools._validar_argumentos_herramienta(
        herramienta, argumentos
    )
    if error_argumentos:
        return f"No ejecuté {nombre}: argumentos inválidos ({error_argumentos})"

    if _es_acknowledgment(texto) and not confirmacion_previa:
        motivo_bloqueo = "respuesta breve sin acción pendiente"
        print(
            f"[herramienta] id={solicitud_id} herramienta={nombre} "
            f"rechazada={motivo_bloqueo}"
        )
        return "No ejecuté ninguna herramienta: este mensaje no solicita una acción."
    if not confirmacion_previa and not intencion_determinista:
        if not _es_orden_explicita(texto):
            print(
                f"[herramienta] id={solicitud_id} herramienta={nombre} "
                "rechazada=sin orden explícita"
            )
            return "No ejecuté la herramienta porque el mensaje no contiene una orden explícita."
        if nombre in ("abrir_aplicacion", "cerrar_aplicacion", "abrir_web"):
            if not _argumento_mencionado(texto, argumentos):
                print(
                    f"[herramienta] id={solicitud_id} herramienta={nombre} "
                    "rechazada=objetivo no solicitado"
                )
                return "No ejecuté la herramienta porque el objetivo no aparece en tu mensaje."

    if herramienta.get("requiere_pantalla") and not tools.config.COMPARTIENDO_PANTALLA:
        print(
            f"[herramienta] id={solicitud_id} herramienta={nombre} "
            "rechazada=permiso de pantalla desactivado"
        )
        return "El acceso a la pantalla está desactivado. Pedile al usuario que lo habilite en Jarvis."
    if (
        (herramienta.get("confirmar") or herramienta.get("confirmar_siempre"))
        and tools.permiso_control_pc() is not True
    ):
        print(
            f"[herramienta] id={solicitud_id} herramienta={nombre} "
            "rechazada=permiso de control desactivado"
        )
        return (
            "No puedo ejecutar esa acción hasta que autorices el control del "
            "ordenador en el inicio o en Configuración."
        )

    clave = (
        solicitud_id,
        nombre,
        json.dumps(argumentos, ensure_ascii=False, sort_keys=True),
    )
    with _EJECUCIONES_LOCK:
        if clave in _EJECUCIONES:
            print(
                f"[herramienta] id={solicitud_id} herramienta={nombre} "
                "rechazada=acción duplicada"
            )
            return "No ejecuté la acción porque ya fue procesada para este mensaje."
        _EJECUCIONES.add(clave)

    motivo = _texto_diagnostico(
        razon or ("confirmación vigente" if confirmacion_previa else texto)
    )
    print(
        f"[herramienta] id={solicitud_id} herramienta={nombre} "
        f"motivo={motivo[:160]!r} confirmacion="
        f"{'vigente' if confirmacion_previa else 'no requerida'} resultado=iniciada"
    )
    try:
        if confirmacion_previa:
            resultado = tools.ejecutar(
                nombre,
                argumentos,
                confirmacion_previa=True,
            )
        else:
            resultado = tools.ejecutar(nombre, argumentos)
    except Exception as error:
        print(
            f"[herramienta] id={solicitud_id} herramienta={nombre} "
            f"resultado=error tipo={type(error).__name__}"
        )
        raise
    print(
        f"[herramienta] id={solicitud_id} herramienta={nombre} resultado=completada"
    )
    return resultado


def _normalizar(texto):
    sin_acentos = unicodedata.normalize("NFD", texto.casefold())
    return "".join(
        caracter
        for caracter in sin_acentos
        if unicodedata.category(caracter) != "Mn"
    )


def _ejecutar(intencion, herramienta, argumentos):
    try:
        contexto = _SOLICITUD_ACTUAL.get()
        if contexto is None:
            with contexto_solicitud(uuid4().hex, "texto", intencion):
                respuesta = ejecutar_herramienta(
                    herramienta,
                    argumentos,
                    razon=intencion,
                    intencion_determinista=True,
                )
        else:
            respuesta = ejecutar_herramienta(
                herramienta,
                argumentos,
                razon=intencion,
                intencion_determinista=True,
            )
    except Exception as error:
        respuesta = f"No pude ejecutar {herramienta}: {error}"
    return ResultadoLocal(intencion, respuesta)


def es_confirmacion(texto):
    return _normalizar(texto).strip(" \t\r\n.,!?¿¡") in {
        "si",
        "sí",
        "dale",
        "ok",
        "okay",
        "de acuerdo",
    }


def extraer_accion_pendiente(texto):
    """Reconoce únicamente preguntas explícitas para abrir una app permitida."""
    normalizado = _normalizar(texto)
    coincide = re.search(
        r"\b(?:queres|quieres|te gustaria|preferis)\b.{0,45}"
        r"\b(?:que\s+)?(?:abra|abrir|abrirme|abra)\s+"
        r"(?:(?:la|el|una|un)\s+)?"
        r"(?:(?:aplicacion|app|programa)(?:\s+de)?\s+)?"
        r"(?P<aplicacion>[\w .+-]+?)\s*[?¿!]*$",
        normalizado,
    )
    if not coincide or not texto.rstrip().endswith("?"):
        return None
    aplicacion = coincide.group("aplicacion").strip(" .,!¿?")
    if not aplicacion:
        return None
    aplicacion = tools.ALIAS_APPS.get(aplicacion, aplicacion)
    resuelta = tools.resolver_aplicacion(aplicacion)
    if not resuelta:
        return None
    return "abrir_aplicacion", {"nombre": resuelta}


def _carpeta_conocida(nombre):
    opciones = {
        "descargas": ("Downloads", "Descargas"),
        "documentos": ("Documents", "Documentos"),
        "escritorio": ("Desktop", "Escritorio"),
        "proyectos": ("Projects", "Proyectos"),
    }
    for componente in opciones.get(nombre, ()):
        ruta = Path.home() / componente
        if ruta.is_dir():
            return str(ruta)
    return None


def _abrir_solicitado(normalizado, texto_original):
    sitios = {
        "google": "https://www.google.com/",
        "youtube": "https://www.youtube.com/",
        "youtube music": "https://music.youtube.com/",
        "twitch": "https://www.twitch.tv/",
        "spotify web": "https://open.spotify.com/",
    }
    if re.search(r"\b(?:abre|abrime|abrir|abri)\s+(?:el\s+)?navegador\b", normalizado):
        return _ejecutar(
            "OPEN_WEBSITE",
            "abrir_web",
            {"url": "https://www.google.com/"},
        )

    url = re.search(
        r"\b(?:abre|abrime|abrir|abri)\s+(?:(?:la|el)\s+)?"
        r"(?:pagina|sitio|web)\s+(https?://\S+)",
        normalizado,
    )
    if url:
        url_original = re.search(r"https?://\S+", texto_original, re.IGNORECASE)
        if url_original:
            return _ejecutar(
                "OPEN_WEBSITE",
                "abrir_web",
                {"url": url_original.group(0).rstrip(".,;:")},
            )

    apertura = re.match(
        r"\s*(?:jarvis[\s,.:;!?-]+)?"
        r"(?:(?:por favor|porfa)\s+)?"
        r"(?:(?:(?:me\s+)?(?:podes|podrias|puedes|quiero|necesito)\s+)(?:que\s+)?)?"
        r"(?:me\s+)?"
        r"(?:abrirme|abrir|abre|abrime|abreme|abri|abris|abras|abra|abran|"
        r"lanza|lanzar|inicia|iniciar)\s+"
        r"(?:(?:la|el|una|un)\s+)?"
        r"(?:(?:aplicacion|app|programa)(?:\s+de)?\s+)?",
        normalizado,
    )
    if not apertura:
        dominio = re.match(
            r"\s*(?:jarvis[\s,.:;!?-]+)?"
            r"(?:https?://)?(?:www\.)?[a-z0-9][a-z0-9.-]+\.[a-z]{2,}(?:/\S*)?\s*$",
            normalizado,
        )
        if dominio:
            url_texto = texto_original.strip(" \t\r\n¿¡.!?,;:")
            return _ejecutar("OPEN_WEBSITE", "abrir_web", {"url": url_texto})
        return None

    nombre = normalizado[apertura.end():].strip(" \t\r\n.!?,;:")
    nombre = re.sub(r"[,;\s]+(?:por favor|porfa|ahora|ya|para mi)$", "", nombre)
    if not nombre:
        return ResultadoLocal(
            "OPEN_APPLICATION",
            "Decime el nombre de la aplicación o sitio que querés abrir.",
        )
    if re.search(r"\s+(?:y|luego|despues)\s+", nombre):
        return None
    nombre = tools.ALIAS_APPS.get(nombre, nombre)
    if nombre in sitios:
        return _ejecutar("OPEN_WEBSITE", "abrir_web", {"url": sitios[nombre]})
    aplicacion = tools.resolver_aplicacion(nombre)
    if not aplicacion:
        return ResultadoLocal(
            "OPEN_APPLICATION",
            f"No encontré una aplicación instalada que coincida con «{nombre}».",
        )
    return _ejecutar(
        "OPEN_APPLICATION",
        "abrir_aplicacion",
        {"nombre": aplicacion},
    )


def procesar_comando_local(texto):
    """Ejecuta solo órdenes locales explícitas que tienen parámetros inequívocos."""
    if not isinstance(texto, str) or not texto.strip():
        return None
    normalizado = _normalizar(texto.strip(" \t\r\n¿¡"))
    normalizado = re.sub(r"^jarvis[\s,.:;!?-]+", "", normalizado)

    coincide = re.search(
        r"\b(?:abre|abrime|abrir|abri)\b.{0,15}"
        r"\b(?:la\s+)?carpeta(?:\s+de)?\s+"
        r"(?P<nombre>descargas|documentos|escritorio|proyectos)\b",
        normalizado,
    )
    if coincide:
        nombre = coincide.group("nombre")
        ruta = _carpeta_conocida(nombre)
        if ruta:
            return _ejecutar(
                "OPEN_FOLDER",
                "abrir_carpeta",
                {"ruta": ruta},
            )
        return ResultadoLocal(
            "OPEN_FOLDER",
            f"No tengo registrada tu carpeta de {nombre}. Decime su ruta exacta para abrirla.",
        )

    abierto = _abrir_solicitado(normalizado, texto)
    if abierto is not None:
        return abierto

    cierre = re.match(
        r"\s*(?:por favor\s+)?(?:cerra|cerrar|cierra|cerrame)\s+"
        r"(?:(?:la|el)\s+)?(?:(?:aplicacion|programa|app)\s+)?"
        r"(?P<nombre>[\w .+-]+?)\s*[.!?]*$",
        normalizado,
    )
    if cierre:
        nombre = cierre.group("nombre").strip()
        aplicacion = tools.resolver_aplicacion(nombre)
        if not aplicacion:
            return ResultadoLocal(
                "CLOSE_APPLICATION",
                f"No encontré una aplicación permitida que coincida con «{nombre}».",
            )
        return _ejecutar(
            "CLOSE_APPLICATION",
            "cerrar_aplicacion",
            {"nombre": aplicacion},
        )

    coincide = re.search(
        r"\b(?:que hora es|decime la hora|decime la fecha|hora actual|"
        r"que dia es hoy|que fecha es hoy|fecha de hoy)\b",
        normalizado,
    )
    if coincide:
        return _ejecutar("GET_LOCAL_TIME", "hora_actual", {})

    consulta_sistema = re.search(
        r"\b(?:ram|memoria|cpu|procesador|bateria|disco|estado del sistema)\b",
        normalizado,
    )
    pregunta_sistema = re.search(
        r"\b(?:cuanto|cuanta|como|cual|decime|mostrame|consulta|informa|"
        r"revisa|que|uso|utiliza|utilizando|usando)\b",
        normalizado,
    )
    if consulta_sistema and pregunta_sistema:
        return _ejecutar("GET_SYSTEM_INFO", "info_sistema", {})

    coincide = re.search(
        r"\b(?:subi|subime|sube|aumenta|baja|bajame|reduce|silencia|"
        r"silencia)\b.{0,28}\bvolumen\b|\bvolumen\b.{0,20}\b"
        r"(?:subi|subime|sube|aumenta|baja|bajame|reduce|silencia)\b",
        normalizado,
    )
    if coincide:
        verbo = normalizado[coincide.start():coincide.end()]
        if re.search(r"\b(?:silencia)\b", verbo):
            accion = "silenciar"
        elif re.search(r"\b(?:baja|bajame|reduce)\b", verbo):
            accion = "bajar"
        else:
            accion = "subir"
        return _ejecutar(
            "CONTROL_VOLUME",
            "control_volumen",
            {"accion": accion},
        )

    coincide = re.search(
        r"\b(?:busca|buscame|buscar|encontra|encontrame|encontrar)\b"
        r".{0,50}\b(?:archivos?|documentos?)\b.{0,20}"
        r"\b(pdf|docx?|xlsx?|imagenes?|fotos?)\b",
        normalizado,
    )
    if coincide:
        extension = coincide.group(1).casefold()
        consulta = {
            "pdf": ".pdf",
            "doc": ".doc",
            "docx": ".docx",
            "xls": ".xls",
            "xlsx": ".xlsx",
            "imagen": ".png",
            "imagenes": ".png",
            "foto": ".jpg",
            "fotos": ".jpg",
        }.get(extension, f".{extension}")
        return _ejecutar(
            "SEARCH_FILES",
            "buscar_archivos",
            {"consulta": consulta},
        )

    coincide = re.search(
        r"\b(?:que|cuales|lista|listame|mostrame)\b.{0,40}"
        r"\b(?:aplicaciones|apps|programas)\b.{0,30}"
        r"\b(?:instaladas|instalados|tengo|hay)\b",
        normalizado,
    )
    if coincide:
        return _ejecutar(
            "LIST_INSTALLED_APPS",
            "listar_aplicaciones_instaladas",
            {},
        )

    coincide = re.search(
        r"\b(?:recordame|recorda me|recuerdame|recuerda me)\s+en\s+"
        r"(?P<minutos>\d{1,4})\s+minutos?\b(?:\s+(?P<mensaje>.+))?",
        texto,
        re.IGNORECASE,
    )
    if coincide:
        mensaje = (coincide.group("mensaje") or "").strip(" .,!¿?")
        if not mensaje:
            return ResultadoLocal(
                "CREATE_REMINDER",
                "¿Qué querés que te recuerde?",
            )
        return _ejecutar(
            "CREATE_REMINDER",
            "poner_recordatorio",
            {"minutos": int(coincide.group("minutos")), "mensaje": mensaje},
        )

    coincide = re.search(
        r"\b(?:recordame|recorda me|recuerdame|recuerda me)\s+a\s+"
        r"las\s+(?P<hora>\d{1,2}:\d{2})\b(?:\s+(?P<mensaje>.+))?",
        texto,
        re.IGNORECASE,
    )
    if coincide:
        mensaje = (coincide.group("mensaje") or "").strip(" .,!¿?")
        if not mensaje:
            return ResultadoLocal(
                "CREATE_REMINDER",
                "¿Qué querés que te recuerde a esa hora?",
            )
        return _ejecutar(
            "CREATE_REMINDER",
            "crear_alerta",
            {"hora": coincide.group("hora"), "mensaje": mensaje},
        )

    return None
