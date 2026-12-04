"""Explicit installer for the optional, checksummed Sherpa-ONNX Wake Word model."""
import sys

from wake_word import WakeWordError, descargar_modelo


if __name__ == "__main__":
    try:
        ruta = descargar_modelo()
    except (WakeWordError, OSError) as error:
        print(
            f"No pude instalar el modelo Wake Word: {type(error).__name__}: {error}",
            file=sys.stderr,
        )
        raise SystemExit(1) from error
    print(f"Modelo Wake Word oficial verificado en: {ruta}")

