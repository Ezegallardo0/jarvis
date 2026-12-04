"""Optional Sherpa-ONNX keyword spotting, separate from conversational STT."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import tempfile
import threading
from urllib.request import urlopen

import config


MODEL_NAME = "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20"
MODEL_ARCHIVE_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/"
    f"{MODEL_NAME}.tar.bz2"
)
MODEL_ARCHIVE_SIZE = 32_885_699
MODEL_ARCHIVE_SHA256 = (
    "68447f4fbc67e70eee3a93961f36e81e98f47aef73ce7e7ca00885c6cd3616a6"
)
MODEL_FILES = {
    "encoder": "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
    "decoder": "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
    "joiner": "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
    "tokens": "tokens.txt",
}
_ARCHIVE_FILES = set(MODEL_FILES.values()) | {"en.phone"}
_SPOTTER = None
_SPOTTER_PATH = None
_SPOTTER_LOCK = threading.Lock()


class WakeWordError(RuntimeError):
    """Wake-word model is unavailable or could not be initialized."""


def _modelo_dir(model_dir=None):
    return Path(model_dir or config.WAKE_WORD_MODEL_DIR).expanduser()


def modelo_instalado(model_dir=None):
    carpeta = _modelo_dir(model_dir)
    manifiesto = carpeta / "install_manifest.json"
    if not manifiesto.is_file():
        return False
    try:
        datos = json.loads(manifiesto.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(datos, dict):
        return False
    return (
        datos.get("archive_sha256") == MODEL_ARCHIVE_SHA256
        and all((carpeta / nombre).is_file() for nombre in MODEL_FILES.values())
        and (carpeta / "keywords.txt").is_file()
    )


def _generar_keywords(lexicon_text):
    for linea in lexicon_text.splitlines():
        partes = linea.split()
        if not partes:
            continue
        palabra = partes[0].split("(", 1)[0].upper()
        if palabra == "JARVIS" and len(partes) > 1:
            return f"{' '.join(partes[1:])} :1.0 #0.55 @JARVIS\n"
    raise WakeWordError(
        "El léxico oficial del modelo no contiene la pronunciación de JARVIS."
    )


def _extraer_modelo(archivo, destino):
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    encontrados = set()
    try:
        with tarfile.open(archivo, mode="r:bz2") as paquete:
            for miembro in paquete:
                ruta = PurePosixPath(miembro.name)
                if ruta.is_absolute() or ".." in ruta.parts:
                    raise WakeWordError(
                        "El archivo del modelo contiene una ruta de extracción insegura."
                    )
                if not ruta.parts or ruta.parts[0] != MODEL_NAME:
                    continue
                if len(ruta.parts) != 2 or ruta.name not in _ARCHIVE_FILES:
                    continue
                if not miembro.isfile() or miembro.size > 20_000_000:
                    raise WakeWordError(
                        f"El archivo del modelo no es un archivo regular válido: {miembro.name}"
                    )
                if ruta.name in encontrados:
                    raise WakeWordError(
                        f"El archivo del modelo contiene un duplicado: {ruta.name}"
                    )
                fuente = paquete.extractfile(miembro)
                if fuente is None:
                    raise WakeWordError(
                        f"No pude leer el componente {ruta.name} del modelo."
                    )
                with fuente, (destino / ruta.name).open("wb") as salida:
                    shutil.copyfileobj(fuente, salida)
                encontrados.add(ruta.name)
    except (OSError, tarfile.TarError) as error:
        raise WakeWordError(
            f"No pude abrir el archivo oficial del modelo: {error}"
        ) from error

    faltantes = _ARCHIVE_FILES - encontrados
    if faltantes:
        raise WakeWordError(
            "Al archivo del modelo le faltan componentes: "
            + ", ".join(sorted(faltantes))
        )
    (destino / "keywords.txt").write_text(
        _generar_keywords((destino / "en.phone").read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    (destino / "install_manifest.json").write_text(
        json.dumps(
            {
                "model": MODEL_NAME,
                "archive_sha256": MODEL_ARCHIVE_SHA256,
                "keyword": "JARVIS",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def descargar_modelo(model_dir=None):
    """Download only when explicitly requested; verify archive before extraction."""
    destino = _modelo_dir(model_dir)
    if modelo_instalado(destino):
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        raise WakeWordError(
            f"El directorio {destino} ya existe pero no contiene una instalación "
            "válida. Conservé su contenido; revisalo antes de reintentar."
        )

    with tempfile.TemporaryDirectory(
        prefix="jarvis-wake-word-", dir=destino.parent
    ) as temporal:
        temporal = Path(temporal)
        archivo = temporal / f"{MODEL_NAME}.tar.bz2"
        digest = hashlib.sha256()
        recibidos = 0
        try:
            with urlopen(MODEL_ARCHIVE_URL, timeout=120) as respuesta:
                with archivo.open("wb") as salida:
                    while True:
                        bloque = respuesta.read(1024 * 1024)
                        if not bloque:
                            break
                        recibidos += len(bloque)
                        if recibidos > MODEL_ARCHIVE_SIZE:
                            raise WakeWordError(
                                "El archivo del modelo excedió el tamaño oficial."
                            )
                        digest.update(bloque)
                        salida.write(bloque)
        except WakeWordError:
            raise
        except OSError as error:
            raise WakeWordError(
                f"No pude descargar el modelo Wake Word: {error}"
            ) from error
        if (
            recibidos != MODEL_ARCHIVE_SIZE
            or digest.hexdigest() != MODEL_ARCHIVE_SHA256
        ):
            raise WakeWordError(
                "La descarga del modelo Wake Word no coincide con el tamaño o "
                "hash oficial."
            )

        staging = temporal / "install"
        _extraer_modelo(archivo, staging)
        os.replace(staging, destino)
    return destino


def obtener_spotter(model_dir=None):
    """Create one CPU-only spotter and reuse it between standby sessions."""
    global _SPOTTER, _SPOTTER_PATH

    carpeta = _modelo_dir(model_dir)
    if not modelo_instalado(carpeta):
        raise WakeWordError(
            "El modelo Wake Word no está instalado. Ejecutá "
            "`python download_wake_word_model.py` y reiniciá JARVIS."
        )
    with _SPOTTER_LOCK:
        if _SPOTTER is not None and _SPOTTER_PATH == carpeta.resolve():
            return _SPOTTER
        try:
            import sherpa_onnx

            spotter = sherpa_onnx.KeywordSpotter(
                tokens=str(carpeta / MODEL_FILES["tokens"]),
                encoder=str(carpeta / MODEL_FILES["encoder"]),
                decoder=str(carpeta / MODEL_FILES["decoder"]),
                joiner=str(carpeta / MODEL_FILES["joiner"]),
                keywords_file=str(carpeta / "keywords.txt"),
                num_threads=1,
                sample_rate=16000,
                feature_dim=80,
                max_active_paths=4,
                keywords_score=1.0,
                keywords_threshold=0.55,
                provider="cpu",
            )
        except (ImportError, OSError, RuntimeError, TypeError, ValueError) as error:
            raise WakeWordError(
                f"No pude inicializar KeywordSpotter: {type(error).__name__}: {error}"
            ) from error
        _SPOTTER = spotter
        _SPOTTER_PATH = carpeta.resolve()
        return spotter


def resultado_es_jarvis(resultado):
    if not resultado:
        return False
    try:
        datos = json.loads(resultado)
    except (TypeError, ValueError):
        return str(resultado).strip().casefold() == "jarvis"
    return str(datos.get("keyword", "")).strip().casefold() == "jarvis"


def cerrar_spotter():
    global _SPOTTER, _SPOTTER_PATH
    with _SPOTTER_LOCK:
        _SPOTTER = None
        _SPOTTER_PATH = None

