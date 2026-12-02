"""Descarga manual y verificable del modelo español de sherpa-onnx."""
import hashlib
import json
import sys
from pathlib import Path
from urllib.request import urlopen

import config


MODEL_ID = "csukuangfj/sherpa-onnx-streaming-zipformer-es-kroko-2025-08-06"
MODEL_REVISION = "20cf7a4921613397841d31168796cade5b866585"
MODEL_FILES = {
    "decoder.onnx": (
        617488,
        "sha256",
        "d4ce176b94b25f7acc88717bc3f704fcf5d6e131aaac2e0cabab3885541181ee",
    ),
    "encoder.onnx": (
        154878102,
        "sha256",
        "2d9f5ef87d1a5257f8a6687e21501c56f3aa2fcbfcfab9364dcc4ce4e06ae81b",
    ),
    "joiner.onnx": (
        336817,
        "sha256",
        "dae35df88d676e320fcdb99217328e66dcf722bf11b0f2459e14ddb5b982ded5",
    ),
    "tokens.txt": (
        6385,
        "git-sha1",
        "2527102626566f6c90aea268e7d08712881a5288",
    ),
}


def _digest(ruta, algorithm):
    digest = hashlib.sha256() if algorithm == "sha256" else hashlib.sha1()
    if algorithm == "git-sha1":
        digest.update(f"blob {ruta.stat().st_size}\0".encode("ascii"))
    with ruta.open("rb") as archivo:
        for bloque in iter(lambda: archivo.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def _es_valido(ruta, tamano, algorithm, expected_digest):
    return (
        ruta.is_file()
        and ruta.stat().st_size == tamano
        and _digest(ruta, algorithm) == expected_digest
    )


def descargar_modelo(model_dir=None):
    if model_dir is None:
        ruta_configuracion = config.CARPETA_DATOS / "dispositivos_audio.json"
        try:
            preferencias = json.loads(ruta_configuracion.read_text(encoding="utf-8"))
        except FileNotFoundError:
            preferencias = {}
        except (OSError, ValueError) as error:
            raise RuntimeError(
                f"No pude leer la carpeta del modelo configurada: {error}"
            ) from error
        if not isinstance(preferencias, dict):
            raise RuntimeError("La configuración local de Jarvis no es válida.")
        model_dir = preferencias.get("sherpa_model_dir") or config.SHERPA_MODEL_DIR
    destino = Path(model_dir).expanduser()
    destino.mkdir(parents=True, exist_ok=True)
    base_url = (
        f"https://huggingface.co/{MODEL_ID}/resolve/{MODEL_REVISION}/"
    )
    for nombre, (tamano, algoritmo, digest_esperado) in MODEL_FILES.items():
        ruta = destino / nombre
        if _es_valido(ruta, tamano, algoritmo, digest_esperado):
            print(f"Ya verificado: {ruta}")
            continue

        temporal = ruta.with_name(ruta.name + ".part")
        print(f"Descargando {nombre} ({tamano / 1_000_000:.1f} MB)...")
        digest = hashlib.sha256() if algoritmo == "sha256" else hashlib.sha1()
        if algoritmo == "git-sha1":
            digest.update(f"blob {tamano}\0".encode("ascii"))
        bytes_recibidos = 0
        try:
            with urlopen(base_url + nombre, timeout=60) as respuesta:
                with temporal.open("wb") as archivo:
                    while True:
                        bloque = respuesta.read(1024 * 1024)
                        if not bloque:
                            break
                        archivo.write(bloque)
                        digest.update(bloque)
                        bytes_recibidos += len(bloque)
            if (
                bytes_recibidos != tamano
                or digest.hexdigest() != digest_esperado
            ):
                raise RuntimeError(
                    f"El hash esperado o el tamaño no coincide para {nombre}."
                )
            temporal.replace(ruta)
        except Exception as error:
            temporal.unlink(missing_ok=True)
            raise RuntimeError(
                f"No pude descargar/verificar {nombre}: {type(error).__name__}: {error}"
            ) from error
        print(f"Descargado y verificado: {ruta}")
    return destino


if __name__ == "__main__":
    try:
        directorio = descargar_modelo()
    except Exception as error:
        print(f"Error al descargar el modelo sherpa-onnx: {error}", file=sys.stderr)
        raise SystemExit(1) from error
    print(f"Modelo local listo en: {directorio}")
