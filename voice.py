"""Voz: reconocimiento local y síntesis mediante Cartesia, Piper o ElevenLabs."""
import os
import re
import tempfile
import threading
import time
import unicodedata
import wave
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import config

SR = 16000
CARTESIA_TTS_URL = "https://api.cartesia.ai/tts/bytes"
CARTESIA_API_VERSION = "2026-08-14"
CARTESIA_TTS_MODEL = "sonic-3.6"
CARTESIA_SAMPLE_RATE = 24000
_PIPER_REVISION = "e7229f7d33a10e145e109b886d661984201ac3c4"
_PIPER_FILES = {
    f"{config.PIPER_MODELO_VOZ}.onnx": 63122309,
    f"{config.PIPER_MODELO_VOZ}.onnx.json": 4963,
}
_PIPER_VOICE = None
_PIPER_LOCK = threading.RLock()
_TTS_ENGINES_LOCK = threading.Lock()
_TTS_ENGINES = []
_AUDIO_STATE_LOCK = threading.Lock()
_AUDIO_GENERATION = 0
_AUDIO_PAUSED = False
_AUDIO_CONTEXT = threading.local()


def detener_audio():
    """Detiene la reproducción de JARVIS y los motores TTS locales activos."""
    global _AUDIO_GENERATION, _AUDIO_PAUSED

    with _AUDIO_STATE_LOCK:
        _AUDIO_GENERATION += 1
        _AUDIO_PAUSED = True
    import sounddevice as sd

    errores = []
    try:
        sd.stop()
    except Exception as error:
        errores.append(f"audio: {error}")
    with _TTS_ENGINES_LOCK:
        motores = list(_TTS_ENGINES)
    for motor in motores:
        try:
            motor.stop()
        except Exception as error:
            errores.append(f"TTS: {error}")
    if errores:
        raise RuntimeError(
            "No pude detener toda la reproducción de voz: " + "; ".join(errores)
        )


def reanudar_audio():
    global _AUDIO_PAUSED

    with _AUDIO_STATE_LOCK:
        _AUDIO_PAUSED = False


def _audio_vigente():
    with _AUDIO_STATE_LOCK:
        if _AUDIO_PAUSED:
            return False
        generacion = _AUDIO_GENERATION
    generacion_tarea = getattr(_AUDIO_CONTEXT, "generation", generacion)
    return generacion_tarea == generacion


@dataclass(frozen=True)
class InterrupcionVoz:
    texto: str


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\w\s]", " ", texto)


def separar_fragmentos(texto, limite=160, final=False):
    """Separa texto ya generado en unidades breves aptas para hablar progresivamente."""
    fragmentos = []
    restante = texto
    while restante:
        corte = next(
            (
                indice + 1
                for indice, caracter in enumerate(restante)
                if caracter in ".!?…"
                and (indice + 1 == len(restante) or restante[indice + 1].isspace())
            ),
            None,
        )
        if corte is None and len(restante) > limite:
            corte = restante.rfind(" ", 0, limite + 1)
            if corte <= 0:
                corte = limite
        if corte is None:
            break
        fragmento = restante[:corte].strip()
        if fragmento:
            fragmentos.append(fragmento)
        restante = restante[corte:].lstrip()
    if final and restante.strip():
        fragmentos.append(restante.strip())
        restante = ""
    return fragmentos, restante


def limpiar_texto_voz(texto):
    """Quita formato y omite bloques de código al preparar texto para TTS."""
    texto = re.sub(r"```.*?```", " código omitido ", texto, flags=re.DOTALL)
    texto = re.sub(r"`([^`]*)`", r"\1", texto)
    texto = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", texto)
    texto = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)
    texto = re.sub(r"^\s{0,3}#{1,6}\s*", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"^\s*[-*+]\s+", "", texto, flags=re.MULTILINE)
    texto = re.sub(r"[*_~|]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _calcular_umbral_voz(nivel_ruido, sensibilidad=None):
    sensibilidad = (
        config.MICROFONO_SENSIBILIDAD
        if sensibilidad is None
        else sensibilidad
    )
    factor = max(0.35, min(1.5, 1.7 - sensibilidad / 100))
    return max(0.00008, nivel_ruido * factor)


def cambiar_modo_silencio(texto):
    """Aplica comandos hablados para silenciar o reactivar la voz de respuesta."""
    pedido = normalizar(texto).strip()
    comandos_silencio = (
        "modo silencio",
        "silenciar",
        "silencia",
        "mute",
        "mutea",
    )
    comandos_voz = (
        "modo voz",
        "modo normal",
        "quitar silencio",
        "desactivar silencio",
        "desmutear",
        "activar voz",
    )
    if pedido.startswith(comandos_silencio):
        config.VOZ_SILENCIADA = True
        return "Modo silencio activado. Sigo escuchando; decí «modo voz» para volver a oír mis respuestas."
    if pedido.startswith(comandos_voz):
        config.VOZ_SILENCIADA = False
        return "Modo voz activado. Ya podés escuchar mis respuestas."
    return None


def _ganancia_audio(audio):
    """Calcula una ganancia constante para elevar habla tenue sin exceder 8x."""
    import numpy as np

    audio = np.asarray(audio, dtype=np.float32)
    if not audio.size:
        return 1.0
    bloque = max(1, SR // 50)
    niveles = [
        float(np.sqrt(np.mean(audio[inicio:inicio + bloque] ** 2)))
        for inicio in range(0, len(audio), bloque)
        if audio[inicio:inicio + bloque].size
    ]
    nivel_referencia = float(np.percentile(niveles, 90)) if niveles else 0
    if nivel_referencia <= 0:
        return 1.0
    return min(8.0, max(1.0, 0.06 / nivel_referencia))


def _ajustar_nivel_audio(audio):
    """Amplifica habla tenue sin permitir que el aumento exceda 8x."""
    import numpy as np

    audio = np.asarray(audio, dtype=np.float32)
    return np.clip(audio * _ganancia_audio(audio), -1.0, 1.0)


def hablar(
    texto,
    api_key=None,
    oido=None,
    cartesia_api_key=None,
    cartesia_voice_id=None,
):
    with _AUDIO_STATE_LOCK:
        if _AUDIO_PAUSED:
            return None
        generacion = _AUDIO_GENERATION
    generacion_anterior = getattr(_AUDIO_CONTEXT, "generation", None)
    _AUDIO_CONTEXT.generation = generacion
    try:
        return _hablar_con_audio(
            texto,
            api_key=api_key,
            oido=oido,
            cartesia_api_key=cartesia_api_key,
            cartesia_voice_id=cartesia_voice_id,
        )
    finally:
        if generacion_anterior is None:
            del _AUDIO_CONTEXT.generation
        else:
            _AUDIO_CONTEXT.generation = generacion_anterior


def _hablar_con_audio(
    texto,
    api_key=None,
    oido=None,
    cartesia_api_key=None,
    cartesia_voice_id=None,
):
    print(f"{config.NOMBRE}: {texto}")
    if not config.USAR_VOZ or config.VOZ_SILENCIADA:
        return None
    limpio = texto
    if config.PROVEEDOR_TTS == "elevenlabs":
        try:
            return _hablar_elevenlabs(limpio, api_key, oido)
        except Exception as error:
            if not _audio_vigente():
                return None
            return _usar_voz_windows(limpio, f"ElevenLabs: {error}")
    if config.PROVEEDOR_TTS == "cartesia":
        try:
            return _hablar_cartesia(
                limpio,
                cartesia_api_key,
                oido,
                voice_id=cartesia_voice_id,
            )
        except Exception as error:
            if not _audio_vigente():
                return None
            try:
                _hablar_piper(limpio, oido)
            except Exception as error_piper:
                if not _audio_vigente():
                    return None
                return _usar_voz_windows(
                    limpio, f"Cartesia: {error}. Piper: {error_piper}"
                )
            mensaje = f"Cartesia: {error}. Se usó Piper como alternativa."
            print(f"({mensaje})")
            return mensaje
    if config.PROVEEDOR_TTS == "piper":
        try:
            return _hablar_piper(limpio, oido)
        except Exception as error:
            if not _audio_vigente():
                return None
            return _usar_voz_windows(limpio, f"Piper: {error}")

    try:
        _hablar_windows(limpio)
    except Exception as e:
        mensaje = f"No se pudo reproducir la voz de Windows: {e}"
        print(f"({mensaje})")
        return mensaje
    return None


def _hablar_windows(texto):
    if not _audio_vigente():
        return
    import pyttsx3

    motor = pyttsx3.init()
    if not _audio_vigente():
        motor.stop()
        return
    with _TTS_ENGINES_LOCK:
        _TTS_ENGINES.append(motor)
    try:
        if not _audio_vigente():
            return
        for voz in motor.getProperty("voices"):
            nombre = (voz.name + voz.id).lower()
            if any(indicador in nombre for indicador in ("spanish", "español", "es-", "_es_")):
                motor.setProperty("voice", voz.id)
                break
        motor.setProperty(
            "rate", round(175 * max(70, min(130, config.VELOCIDAD_VOZ)) / 100)
        )
        motor.setProperty("volume", max(0, min(100, config.VOLUMEN_VOZ)) / 100)
        motor.say(texto)
        motor.runAndWait()
    finally:
        try:
            motor.stop()
        finally:
            with _TTS_ENGINES_LOCK:
                if motor in _TTS_ENGINES:
                    _TTS_ENGINES.remove(motor)


def _usar_voz_windows(texto, motivo):
    try:
        _hablar_windows(texto)
    except Exception as error_windows:
        mensaje = (
            f"No se pudo reproducir audio con {motivo}, ni con la voz de Windows: "
            f"{error_windows}"
        )
        print(f"({mensaje})")
        return mensaje
    mensaje = f"{motivo}. Se usó la voz local de Windows como alternativa."
    print(f"({mensaje})")
    return mensaje


def _cargar_voz_piper():
    global _PIPER_VOICE

    with _PIPER_LOCK:
        if _PIPER_VOICE is not None:
            return _PIPER_VOICE

        import httpx
        from piper import PiperVoice

        carpeta = config.CARPETA_DATOS / "voices" / config.PIPER_MODELO_VOZ
        carpeta.mkdir(parents=True, exist_ok=True)
        for nombre, tamaño_esperado in _PIPER_FILES.items():
            destino = carpeta / nombre
            if destino.is_file() and destino.stat().st_size == tamaño_esperado:
                continue

            ruta_repo = f"es/es_MX/claude/high/{nombre}"
            url = (
                "https://huggingface.co/rhasspy/piper-voices/resolve/"
                f"{_PIPER_REVISION}/{ruta_repo}"
            )
            temporal = destino.with_name(f"{destino.name}.part")
            descargado = 0
            try:
                with httpx.stream(
                    "GET",
                    url,
                    follow_redirects=True,
                    timeout=httpx.Timeout(120, connect=30),
                ) as respuesta:
                    respuesta.raise_for_status()
                    with temporal.open("wb") as archivo:
                        for bloque in respuesta.iter_bytes():
                            archivo.write(bloque)
                            descargado += len(bloque)
                if descargado != tamaño_esperado:
                    raise RuntimeError(
                        f"Descarga incompleta de {nombre}: "
                        f"{descargado} de {tamaño_esperado} bytes."
                    )
                temporal.replace(destino)
            except Exception:
                temporal.unlink(missing_ok=True)
                raise

        _PIPER_VOICE = PiperVoice.load(str(carpeta / f"{config.PIPER_MODELO_VOZ}.onnx"))
        return _PIPER_VOICE


def _leer_wav(ruta):
    import numpy as np

    with wave.open(str(ruta), "rb") as archivo:
        if archivo.getsampwidth() != 2:
            raise ValueError("El formato de audio de voz no es PCM de 16 bits.")
        canales = archivo.getnchannels()
        frecuencia = archivo.getframerate()
        audio = np.frombuffer(
            archivo.readframes(archivo.getnframes()), dtype="<i2"
        ).astype(np.float32) / 32768
    if canales > 1:
        audio = audio.reshape(-1, canales)
    return audio, frecuencia


def _reproducir_audio(audio, frecuencia, oido=None):
    import numpy as np
    import sounddevice as sd

    volumen = max(0, min(100, config.VOLUMEN_VOZ)) / 100
    audio = np.asarray(audio, dtype=np.float32) * volumen
    salida = (
        sd.query_devices(kind="output")
        if config.AUDIO_SALIDA is None
        else sd.query_devices(config.AUDIO_SALIDA, "output")
    )
    frecuencia_salida = int(salida["default_samplerate"])
    if frecuencia != frecuencia_salida:
        cantidad = round(len(audio) * frecuencia_salida / frecuencia)
        posiciones = np.linspace(0, len(audio) - 1, cantidad)
        if getattr(audio, "ndim", 1) > 1:
            audio = np.stack(
                [
                    np.interp(posiciones, np.arange(len(audio)), audio[:, canal])
                    for canal in range(audio.shape[1])
                ],
                axis=1,
            )
        else:
            audio = np.interp(posiciones, np.arange(len(audio)), audio)
    if not _audio_vigente():
        return None
    if oido:
        return oido.reproducir_interrumpible(
            audio, frecuencia_salida, config.AUDIO_SALIDA
        )
    sd.play(
        audio,
        samplerate=frecuencia_salida,
        device=config.AUDIO_SALIDA,
        blocking=True,
    )
    return None


def _hablar_piper(texto, oido=None):
    from piper.config import SynthesisConfig

    with _PIPER_LOCK:
        voz = _cargar_voz_piper()
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "respuesta.wav"
            with wave.open(str(ruta), "wb") as archivo:
                voz.synthesize_wav(
                    texto,
                    archivo,
                    syn_config=SynthesisConfig(
                        length_scale=100 / max(70, min(130, config.VELOCIDAD_VOZ))
                    ),
                )
            audio, frecuencia = _leer_wav(ruta)
            return _reproducir_audio(audio, frecuencia, oido)


def probar_cartesia(texto, api_key, voice_id=None, oido=None):
    """Genera y reproduce una frase mediante Cartesia."""
    if not texto.strip():
        raise ValueError("El texto de prueba está vacío.")
    _hablar_cartesia(texto, api_key, oido, voice_id=voice_id)
    return 200


def _hablar_cartesia(texto, api_key, oido=None, voice_id=None):
    import httpx
    import numpy as np

    clave = str(api_key or "").strip() or os.environ.get(
        "CARTESIA_API_KEY", ""
    ).strip()
    id_voz = str(voice_id or config.CARTESIA_VOICE_ID).strip()
    if not clave:
        raise ValueError(
            "Falta la API key de Cartesia. Ingresala en Ajustes > Audio."
        )
    if not id_voz:
        raise ValueError(
            "Falta un Voice ID de Cartesia. Elegí una voz en play.cartesia.ai/voices."
        )
    if not texto.strip():
        return

    try:
        respuesta = httpx.post(
            CARTESIA_TTS_URL,
            headers={
                "Authorization": f"Bearer {clave}",
                "Cartesia-Version": CARTESIA_API_VERSION,
                "Content-Type": "application/json",
            },
            json={
                "model_id": CARTESIA_TTS_MODEL,
                "transcript": texto,
                "voice": id_voz,
                "language": config.IDIOMA,
                "output_format": {
                    "container": "raw",
                    "encoding": "pcm_s16le",
                    "sample_rate": CARTESIA_SAMPLE_RATE,
                },
                "generation_config": {
                    "speed": max(0.6, min(1.5, config.VELOCIDAD_VOZ / 100))
                },
            },
            timeout=60,
        )
    except httpx.RequestError as error:
        raise RuntimeError(f"No pude conectar con Cartesia: {error}") from error

    if not respuesta.is_success:
        try:
            cuerpo = respuesta.json()
            detalle = cuerpo.get("message") or cuerpo.get("error") or cuerpo
        except (ValueError, AttributeError):
            detalle = respuesta.text
        detalle = str(detalle).replace(clave, "[API key oculta]")[:500]
        raise RuntimeError(
            f"Cartesia respondió HTTP {respuesta.status_code}: {detalle}"
        )
    if not respuesta.content or len(respuesta.content) % 2:
        raise RuntimeError("Cartesia devolvió audio PCM vacío o inválido.")

    audio = np.frombuffer(respuesta.content, dtype="<i2").astype(np.float32) / 32768
    return _reproducir_audio(audio, CARTESIA_SAMPLE_RATE, oido)


def probar_elevenlabs(texto, api_key, voice_id=None, oido=None):
    """Genera y reproduce una frase usando la API de ElevenLabs directamente."""
    if not texto.strip():
        raise ValueError("El texto de prueba está vacío.")
    _hablar_elevenlabs(texto, api_key, oido, voice_id=voice_id)
    return 200


def _hablar_elevenlabs(texto, api_key, oido=None, voice_id=None):
    import httpx
    import numpy as np

    clave = str(api_key or "").strip() or os.environ.get(
        "ELEVENLABS_API_KEY", ""
    ).strip()
    id_voz = (voice_id or config.ELEVENLABS_VOICE_ID).strip()
    if not clave:
        raise ValueError(
            "Falta ELEVENLABS_API_KEY. Ingresala en la interfaz o definila como variable de entorno."
        )
    if not id_voz or id_voz == "TU_VOICE_ID":
        raise ValueError(
            "Falta un Voice ID válido. Copialo desde la voz elegida en ElevenLabs."
        )
    if not texto.strip():
        return

    url = (
        "https://api.elevenlabs.io/v1/text-to-speech/"
        f"{id_voz}"
    )
    try:
        respuesta = httpx.post(
            url,
            params={"output_format": "pcm_24000"},
            headers={"xi-api-key": clave, "Content-Type": "application/json"},
            json={
                "text": texto,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {
                    "speed": max(0.7, min(1.2, config.VELOCIDAD_VOZ / 100))
                },
            },
            timeout=60,
        )
    except httpx.RequestError as error:
        raise RuntimeError(f"No pude conectar con ElevenLabs: {error}") from error

    if not respuesta.is_success:
        detalle = ""
        try:
            cuerpo = respuesta.json()
            detalle = cuerpo.get("detail", cuerpo)
            if isinstance(detalle, dict):
                detalle = detalle.get("message", detalle)
                if isinstance(detalle, dict):
                    detalle = detalle.get("message", detalle)
            detalle = str(detalle).replace(clave, "[API key oculta]")[:500]
        except (ValueError, AttributeError):
            detalle = respuesta.text[:500].replace(clave, "[API key oculta]")
        sufijo = f" Detalle: {detalle}" if detalle else ""
    else:
        sufijo = ""

    if respuesta.status_code == 401:
        raise RuntimeError(
            "ElevenLabs devolvió HTTP 401: la API key no es válida, fue revocada "
            "o está mal copiada. Usá una clave creada en ElevenLabs, no la de Gemini/OpenAI."
            f"{sufijo}"
        )
    if respuesta.status_code == 403:
        raise RuntimeError(
            f"ElevenLabs devolvió HTTP 403: la clave no tiene permiso para usar "
            f"la voz {id_voz}, o la voz no está disponible en esa cuenta. "
            f"Revisá permisos de la clave y acceso a la voz.{sufijo}"
        )
    if respuesta.status_code == 402:
        raise RuntimeError(
            "ElevenLabs devolvió HTTP 402: el plan gratuito no permite usar voces "
            "de la biblioteca mediante la API. Actualizá el plan de ElevenLabs o "
            "seguí usando Piper, que funciona gratis y localmente."
            f"{sufijo}"
        )
    if respuesta.status_code == 429:
        raise RuntimeError(
            f"ElevenLabs alcanzó el límite de uso (HTTP 429). Revisá tu plan y cuota.{sufijo}"
        )
    if not respuesta.is_success:
        raise RuntimeError(
            f"ElevenLabs respondió con HTTP {respuesta.status_code}.{sufijo}"
        )
    if not respuesta.content or len(respuesta.content) % 2:
        raise RuntimeError("ElevenLabs devolvió audio PCM vacío o inválido.")

    audio = np.frombuffer(respuesta.content, dtype="<i2").astype(np.float32) / 32768
    return _reproducir_audio(audio, 24000, oido)


def medir_microfono(dispositivo=None, segundos=5):
    """Devuelve el dispositivo, la frecuencia y el nivel RMS por segundo."""
    import numpy as np
    import sounddevice as sd

    dispositivo = Oido._elegir_microfono_con(sd, dispositivo)
    info = sd.query_devices(dispositivo)
    frecuencia = int(info["default_samplerate"])
    niveles, desbordados = [], []
    with sd.InputStream(
        samplerate=frecuencia,
        channels=1,
        dtype="float32",
        blocksize=max(1, frecuencia // 10),
        device=dispositivo,
    ) as stream:
        for _ in range(segundos):
            bloques = []
            desbordado = False
            for _ in range(10):
                audio, overflow = stream.read(max(1, frecuencia // 10))
                bloques.append(audio)
                desbordado = desbordado or overflow
            nivel = float(np.sqrt(np.mean(np.concatenate(bloques) ** 2)))
            niveles.append(nivel)
            desbordados.append(desbordado)
    return info["name"], dispositivo, frecuencia, niveles, desbordados


def probar_microfono(dispositivo=None):
    """Muestra el nivel de entrada del micrófono seleccionado durante cinco segundos."""
    import sounddevice as sd

    nombre, indice, frecuencia, niveles, desbordados = medir_microfono(dispositivo)
    print(f"Probando: {nombre} (dispositivo {indice}, {frecuencia} Hz).")
    print("Hablá durante cinco segundos.")
    for segundo, nivel in enumerate(niveles, 1):
        marca = " (buffer saturado)" if desbordados[segundo - 1] else ""
        print(f"  {segundo}/5: nivel {nivel:.5f}{marca}")
    if max(niveles, default=0) < 0.001:
        print("No se detectó señal. Revisá el permiso y el nivel de entrada en Windows, o probá otro índice MICROFONO en config.py.")
        print("Dispositivos de entrada disponibles:")
        for indice, dispositivo_info in enumerate(sd.query_devices()):
            if dispositivo_info["max_input_channels"]:
                api = sd.query_hostapis(dispositivo_info["hostapi"])["name"]
                print(f"  {indice}: {dispositivo_info['name']} ({api})")
        print("Para probar otro, poné MICROFONO = índice en config.py y volvé a ejecutar esta prueba.")
    else:
        print("Se detectó señal de audio en el micrófono.")


def probar_reconocimiento(dispositivo=None):
    """Escucha una frase y devuelve lo que reconoce sherpa-onnx."""
    oido = Oido(dispositivo=dispositivo)
    print("Hablá durante ocho segundos; voy a transcribir la grabación completa.")
    audio = oido.grabar_ventana(segundos=8)
    nivel = float(oido.np.sqrt(oido.np.mean(audio**2))) if audio.size else 0
    print(f"Nivel RMS capturado antes de normalizar: {nivel:.6f}")
    if nivel < 0.00008:
        return (
            f"La entrada casi no recibió señal (nivel RMS {nivel:.6f}). "
            "Revisá el volumen y el permiso del micrófono en Windows."
        )
    texto = oido.transcribir(audio)
    return (
        f"sherpa-onnx reconoció: «{texto}»"
        if texto
        else f"Se capturó señal (RMS {nivel:.6f}), pero sherpa-onnx no reconoció palabras."
    )


class Oido:
    def __init__(self, dispositivo=None):
        import numpy as np
        import sounddevice as sd

        self.np, self.sd = np, sd
        self.pausar_escucha = threading.Event()
        self.microfono_silenciado = threading.Event()
        self.bloqueo_audio = threading.Lock()
        self.dispositivo = self._elegir_microfono(dispositivo)
        info = self.sd.query_devices(self.dispositivo)
        self.frecuencia = int(info["default_samplerate"])
        self.ultima_transcripcion_id = None
        hostapi = self.sd.query_hostapis(info["hostapi"])["name"]
        print(
            f"[audio] Micrófono seleccionado: {info['name']} "
            f"(dispositivo {self.dispositivo}, {hostapi}, {self.frecuencia} Hz; "
            f"sherpa-onnx recibe {SR} Hz)"
        )
        from sherpa_stt import SherpaStreamingRecognizer

        self.reconocedor = SherpaStreamingRecognizer()
        self._audio_transcripcion_stream = None
        self._texto_transcripcion_stream = ""
        self.ruido_ambiente = 0.00025
        self.umbral = 0.00008
        self.calibrar()

    def _elegir_microfono(self, seleccion=None):
        return self._elegir_microfono_con(self.sd, seleccion)

    @staticmethod
    def _candidatos_microfono_con(sd, seleccion=None):
        dispositivos = sd.query_devices()
        buscado = config.MICROFONO if seleccion is None else seleccion
        apis = sd.query_hostapis()
        dispositivo_base = None
        hostapi_base = ""
        if isinstance(buscado, dict):
            nombre = str(buscado.get("name", "")).casefold()
            hostapi_base = str(buscado.get("hostapi", ""))
            dispositivo_base = next(
                (
                    (indice, dispositivo)
                    for indice, dispositivo in enumerate(dispositivos)
                    if dispositivo["max_input_channels"]
                    and dispositivo["name"].casefold() == nombre
                    and apis[dispositivo["hostapi"]]["name"].casefold()
                    == hostapi_base.casefold()
                ),
                None,
            )
            if dispositivo_base is None:
                dispositivo_base = next(
                    (
                        (indice, dispositivo)
                        for indice, dispositivo in enumerate(dispositivos)
                        if dispositivo["max_input_channels"]
                        and dispositivo["name"].casefold() == nombre
                    ),
                    None,
                )
            if dispositivo_base is None:
                raise RuntimeError(
                    f"No encontré el micrófono guardado '{buscado.get('name', '')}'. "
                    "Volvé a elegir una entrada desde los ajustes."
                )
        if buscado not in (None, ""):
            if dispositivo_base is None and isinstance(buscado, int):
                if 0 <= buscado < len(dispositivos) and dispositivos[buscado]["max_input_channels"]:
                    dispositivo_base = (buscado, dispositivos[buscado])
            elif dispositivo_base is None:
                buscado = buscado.casefold()
                dispositivo_base = next(
                    (
                        (indice, dispositivo)
                        for indice, dispositivo in enumerate(dispositivos)
                        if dispositivo["max_input_channels"]
                        and buscado in dispositivo["name"].casefold()
                    ),
                    None,
                )
            if dispositivo_base is None:
                disponibles = ", ".join(
                    f"{indice}: {dispositivo['name']}"
                    for indice, dispositivo in enumerate(dispositivos)
                    if dispositivo["max_input_channels"]
                )
                raise RuntimeError(
                    f"No encontré el micrófono '{buscado}'. Entradas disponibles: {disponibles}"
                )
        else:
            predeterminado = sd.default.device[0]
            if predeterminado is None or predeterminado < 0:
                predeterminado = next(
                    (
                        indice
                        for indice, dispositivo in enumerate(dispositivos)
                        if dispositivo["max_input_channels"]
                    ),
                    None,
                )
            if predeterminado is None:
                raise RuntimeError("Windows no detecta ningún dispositivo de entrada de audio.")
            dispositivo_base = (predeterminado, dispositivos[predeterminado])

        assert dispositivo_base is not None
        indice_base, dispositivo_base_info = dispositivo_base
        nombre_base = dispositivo_base_info["name"].casefold()

        def mismo_nombre(nombre):
            nombre = nombre.casefold()
            return nombre == nombre_base or (
                min(len(nombre), len(nombre_base)) >= 16
                and (nombre.startswith(nombre_base) or nombre_base.startswith(nombre))
            )

        preferencia_api = {
            "mme": 0,
            "windows directsound": 1,
            "windows wasapi": 2,
            "windows wdm-ks": 3,
        }
        coincidencias = [
            (indice, dispositivo)
            for indice, dispositivo in enumerate(dispositivos)
            if dispositivo["max_input_channels"]
            and mismo_nombre(dispositivo["name"])
        ]
        if not coincidencias:
            return [indice_base]
        coincidencias.sort(
            key=lambda par: (
                par[0] != indice_base,
                preferencia_api.get(
                    apis[par[1]["hostapi"]]["name"].casefold(), 4
                ),
                par[0],
            )
        )
        return [indice for indice, _ in coincidencias]

    @staticmethod
    def _elegir_microfono_con(sd, seleccion=None):
        return Oido._candidatos_microfono_con(sd, seleccion)[0]

    def calibrar(self):
        """Mide el ruido ambiente para fijar el umbral de detección de voz."""
        errores = []
        seleccion = {
            "name": self.sd.query_devices(self.dispositivo)["name"],
            "hostapi": self.sd.query_hostapis(
                self.sd.query_devices(self.dispositivo)["hostapi"]
            )["name"],
        }
        for dispositivo in self._candidatos_microfono_con(self.sd, seleccion):
            info = self.sd.query_devices(dispositivo)
            frecuencia = int(info["default_samplerate"])
            try:
                with self.sd.InputStream(
                    samplerate=frecuencia,
                    channels=1,
                    dtype="float32",
                    blocksize=max(1, frecuencia // 10),
                    device=dispositivo,
                ) as stream:
                    bloques = []
                    desbordamientos = 0
                    for _ in range(10):
                        bloque, desbordado = stream.read(max(1, frecuencia // 10))
                        bloques.append(bloque)
                        desbordamientos += bool(desbordado)
                audio = self.np.concatenate(bloques)
            except Exception as error:
                errores.append(f"{info['name']} ({dispositivo}): {error}")
                print(
                    f"[audio] No pude abrir {info['name']} "
                    f"(dispositivo {dispositivo}): {error}"
                )
                continue
            self.dispositivo = dispositivo
            self.frecuencia = frecuencia
            break
        else:
            raise RuntimeError(
                "No pude abrir el micrófono en Windows. Probá otra entrada o "
                "conectá de nuevo el headset. " + " | ".join(errores)
            )
        ruido = float(self.np.sqrt(self.np.mean(audio**2)))
        self.ruido_ambiente = ruido
        self.umbral = _calcular_umbral_voz(
            ruido, config.MICROFONO_SENSIBILIDAD
        )
        hostapi = self.sd.query_hostapis(
            self.sd.query_devices(self.dispositivo)["hostapi"]
        )["name"]
        print(
            f"[audio] Captura activa en dispositivo {self.dispositivo} "
            f"({hostapi}, {self.frecuencia} Hz); nivel ambiente RMS={ruido:.6f}, "
            f"umbral VAD={self.umbral:.6f}; bloques perdidos={desbordamientos}"
        )

    def grabar_ventana(self, segundos=8):
        """Captura una ventana fija para probar el micrófono sin depender del detector de voz."""
        bloque = max(1, int(self.frecuencia * 0.1))
        bloques = []
        with self.sd.InputStream(
            samplerate=self.frecuencia,
            channels=1,
            dtype="float32",
            blocksize=bloque,
            device=self.dispositivo,
        ) as stream:
            for _ in range(max(1, int(segundos * self.frecuencia / bloque))):
                audio, _ = stream.read(bloque)
                bloques.append(audio.reshape(-1))
        audio = self.np.concatenate(bloques)
        if self.frecuencia != SR:
            cantidad = round(len(audio) * SR / self.frecuencia)
            audio = self.np.interp(
                self.np.linspace(0, len(audio) - 1, cantidad),
                self.np.arange(len(audio)),
                audio,
            ).astype(self.np.float32)
        return audio

    def grabar_frase(self, espera_max=None, max_seg=15):
        """Graba hasta detectar una frase completa. Devuelve audio o None si pasó espera_max sin hablar."""
        while self.pausar_escucha.is_set():
            return None
        np = self.np
        bloque = max(1, int(self.frecuencia * 0.1))
        pre, buf = [], []
        stream = None
        hablando, silencio, actividad = False, 0, 0
        ganancia = 1.0
        nivel_maximo = 0.0
        desbordamientos = 0
        inicio = time.time()
        ultimo_log_nivel = time.monotonic()
        nivel_maximo_ventana = 0.0
        print(
            f"[audio] Capturando desde el dispositivo {self.dispositivo} "
            f"a {self.frecuencia} Hz."
        )
        with self.sd.InputStream(
            samplerate=self.frecuencia,
            channels=1,
            dtype="float32",
            blocksize=bloque,
            device=self.dispositivo,
        ) as s:
            while True:
                datos, desbordado = s.read(bloque)
                desbordamientos += bool(desbordado)
                if self.pausar_escucha.is_set():
                    break
                nivel = float(np.sqrt(np.mean(datos**2)))
                nivel_maximo = max(nivel_maximo, nivel)
                nivel_maximo_ventana = max(nivel_maximo_ventana, nivel)
                if time.monotonic() - ultimo_log_nivel >= 5:
                    print(
                        f"[audio] Micrófono activo; pico RMS de entrada en 5 s="
                        f"{nivel_maximo_ventana:.6f}, umbral VAD={self.umbral:.6f}."
                    )
                    nivel_maximo_ventana = 0.0
                    ultimo_log_nivel = time.monotonic()
                if not hablando:
                    self.ruido_ambiente = (
                        self.ruido_ambiente * 0.99 + nivel * 0.01
                    )
                    self.umbral = _calcular_umbral_voz(
                        self.ruido_ambiente, config.MICROFONO_SENSIBILIDAD
                    )
                if nivel >= self.umbral:
                    if not hablando:
                        actividad += 1
                        pre = (pre + [datos])[-3:]
                        if actividad < 2:
                            if espera_max and time.time() - inicio > espera_max:
                                return None
                            continue
                        buf = list(pre)
                        hablando = True
                        ganancia = _ganancia_audio(
                            np.concatenate(buf).reshape(-1)
                        )
                        print(
                            f"[audio] Voz detectada: RMS={nivel:.6f}, "
                            f"umbral={self.umbral:.6f}, "
                            f"ganancia STT={ganancia:.2f}x."
                        )
                        stream = self.reconocedor.create_stream()
                        for previo in buf:
                            self._aceptar_bloque(stream, previo, ganancia)
                    else:
                        buf.append(datos)
                        self._aceptar_bloque(stream, datos, ganancia)
                    silencio = 0
                elif hablando:
                    buf.append(datos)
                    self._aceptar_bloque(stream, datos, ganancia)
                    silencio += 1
                    if silencio >= 8:  # 0,8 s de silencio = fin de frase
                        break
                else: 
                    actividad = 0
                    pre = (pre + [datos])[-3:]
                    if espera_max and time.time() - inicio > espera_max:
                        return None
                if hablando and len(buf) * 0.1 > max_seg:
                    break
        if self.pausar_escucha.is_set() or not buf:
            return None
        audio = np.concatenate(buf).flatten()
        if len(audio) <= self.frecuencia * 0.4:
            return None
        if self.frecuencia != SR:
            cantidad = round(len(audio) * SR / self.frecuencia)
            audio = np.interp(
                np.linspace(0, len(audio) - 1, cantidad),
                np.arange(len(audio)),
                audio,
            ).astype(np.float32)
        rms = float(np.sqrt(np.mean(audio**2))) if audio.size else 0.0
        duracion = len(audio) / SR
        if desbordamientos:
            print(f"[audio] Se perdieron {desbordamientos} bloques durante la captura.")
        print(
            f"[audio] Frase capturada: {duracion:.2f} s, RMS={rms:.6f}, "
            f"pico={float(np.max(np.abs(audio))):.6f}, "
            f"pico de entrada={nivel_maximo:.6f}."
        )
        audio = _ajustar_nivel_audio(audio)
        if stream is not None:
            self._audio_transcripcion_stream = audio
            self._texto_transcripcion_stream = self.reconocedor.finish_stream(stream)
        return audio

    def transcribir(self, audio):
        if audio is None:
            print("[sherpa] No se inició STT: no se capturó una frase.")
            return ""
        self.ultima_transcripcion_id = uuid4().hex
        if audio is self._audio_transcripcion_stream:
            self._audio_transcripcion_stream = None
            texto = self._texto_transcripcion_stream
            self._texto_transcripcion_stream = ""
        else:
            stream = self.reconocedor.create_stream()
            self._aceptar_bloque(stream, audio)
            texto = self.reconocedor.finish_stream(stream)
        if texto:
            print(f"[sherpa] Transcripción recibida ({len(texto)} caracteres).")
        else:
            print("[sherpa] El modelo no reconoció texto en la frase capturada.")
        return texto

    def cerrar(self):
        self.pausar_escucha.set()
        self._audio_transcripcion_stream = None
        self._texto_transcripcion_stream = ""
        if self.reconocedor is not None:
            self.reconocedor.close()
            self.reconocedor = None

    def _aceptar_bloque(self, stream, audio, ganancia=1.0):
        np = self.np
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        if self.frecuencia != SR:
            cantidad = max(1, round(len(audio) * SR / self.frecuencia))
            audio = np.interp(
                np.linspace(0, len(audio) - 1, cantidad),
                np.arange(len(audio)),
                audio,
            ).astype(np.float32)
        if ganancia != 1.0:
            audio = np.clip(audio * ganancia, -1.0, 1.0)
        self.reconocedor.accept_audio(stream, audio)

    def reproducir_interrumpible(self, audio, samplerate, dispositivo_salida):
        """Reproduce la respuesta y la corta si detecta voz del usuario."""
        np, sd = self.np, self.sd
        bloque = max(1, int(self.frecuencia * 0.05))
        umbral_interrupcion = max(0.0008, min(self.umbral * 1.25, 0.003))
        umbral_fin_frase = max(0.0004, self.umbral * 0.7)
        previos = []
        frase = []
        actividad = 0
        silencio = 0
        hablando = False
        bloques_frase = 0
        microfono_silenciado = False
        sd.play(
            audio,
            samplerate=samplerate,
            device=dispositivo_salida,
            blocking=False,
        )
        try:
            with sd.InputStream(
                samplerate=self.frecuencia,
                channels=1,
                dtype="float32",
                blocksize=bloque,
                device=self.dispositivo,
            ) as stream:
                while True:
                    salida = sd.get_stream()
                    reproduciendo = salida is not None and salida.active
                    if not reproduciendo and not hablando:
                        break
                    if self.microfono_silenciado.is_set():
                        microfono_silenciado = True
                        break
                    datos, _ = stream.read(bloque)
                    nivel = float(np.sqrt(np.mean(datos**2)))
                    if not hablando:
                        previos = (previos + [datos.copy()])[-6:]
                        if nivel >= umbral_interrupcion:
                            actividad += 1
                            if actividad >= 3:
                                hablando = True
                                frase = list(previos)
                                sd.stop()
                        else:
                            actividad = 0
                    else:
                        frase.append(datos.copy())
                        bloques_frase += 1
                        silencio = silencio + 1 if nivel < umbral_fin_frase else 0
                        if silencio >= 10 or bloques_frase >= 400:
                            break
        except Exception:
            sd.stop()
            raise

        if microfono_silenciado:
            sd.stop()
            return None
        if not hablando:
            return None
        audio_usuario = np.concatenate(frase).flatten()
        if self.frecuencia != SR:
            cantidad = round(len(audio_usuario) * SR / self.frecuencia)
            audio_usuario = np.interp(
                np.linspace(0, len(audio_usuario) - 1, cantidad),
                np.arange(len(audio_usuario)),
                audio_usuario,
            ).astype(np.float32)
        return InterrupcionVoz(self.transcribir(_ajustar_nivel_audio(audio_usuario)))

    def esperar_activacion(self, al_transcribir=None):
        """Bloquea hasta oír la palabra de activación. Devuelve lo que se dijo después (puede ser '')."""
        while True:
            while self.pausar_escucha.is_set():
                return ""
            with self.bloqueo_audio:
                audio = self.grabar_frase()
                if self.pausar_escucha.is_set():
                    continue
                texto = self.transcribir(audio)
            if not texto:
                continue
            if al_transcribir:
                al_transcribir(texto)
            norm = normalizar(texto)
            for palabra in config.PALABRAS_ACTIVACION:
                if palabra in norm:
                    resto = norm.split(palabra, 1)[1].strip(" ,.")
                    return resto

    def escuchar_continuo(self, al_transcribir=None):
        """Escucha una frase sin requerir palabra de activación."""
        while self.pausar_escucha.is_set():
            return ""
        while not self.pausar_escucha.is_set():
            with self.bloqueo_audio:
                if self.pausar_escucha.is_set():
                    continue
                audio = self.grabar_frase()
                if self.pausar_escucha.is_set():
                    continue
                texto = self.transcribir(audio)
                if texto and al_transcribir:
                    al_transcribir(texto)
            if texto:
                return texto.strip()
        return ""
