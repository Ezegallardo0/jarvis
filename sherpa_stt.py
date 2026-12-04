"""Adaptador local de reconocimiento streaming con sherpa-onnx."""
from pathlib import Path
import sys
import threading

import config


MODEL_FILES = ("encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt")
_RECOGNIZER = None
_RECOGNIZER_KEY = None
_RECOGNIZER_LOCK = threading.Lock()


class SherpaSTTError(RuntimeError):
    """Error de configuración o inicialización del reconocedor local."""


class SherpaStreamingRecognizer:
    def __init__(self, model_dir=None, num_threads=None):
        self.model_dir = Path(model_dir or config.SHERPA_MODEL_DIR).expanduser()
        self.num_threads = num_threads or config.SHERPA_NUM_THREADS
        self.recognizer = self._get_recognizer()

    def _get_recognizer(self):
        global _RECOGNIZER, _RECOGNIZER_KEY

        key = (self.model_dir.resolve(), self.num_threads)
        with _RECOGNIZER_LOCK:
            if _RECOGNIZER is not None and _RECOGNIZER_KEY == key:
                print(f"[sherpa] Reutilizando el modelo local: {self.model_dir}")
                return _RECOGNIZER
            if _RECOGNIZER is not None:
                raise SherpaSTTError(
                    "Ya hay otro modelo sherpa-onnx cargado. Reiniciá Jarvis "
                    "para cambiar el modelo sin mantener dos modelos en memoria."
                )
            missing = [
                filename
                for filename in MODEL_FILES
                if not (self.model_dir / filename).is_file()
            ]
            if missing:
                raise SherpaSTTError(
                    "Falta el modelo local de sherpa-onnx en "
                    f"«{self.model_dir}»: {', '.join(missing)}. "
                    "Descargalo una vez con `python download_sherpa_model.py`."
                )

            try:
                import sherpa_onnx
            except ImportError as error:
                raise SherpaSTTError(
                    "No está instalado sherpa-onnx en el intérprete activo "
                    f"«{sys.executable}». Instalalo en el entorno de Jarvis con "
                    f"`\"{sys.executable}\" -m pip install -r requirements.txt`."
                ) from error

            try:
                recognizer = sherpa_onnx.OnlineRecognizer.from_transducer(
                    tokens=str(self.model_dir / "tokens.txt"),
                    encoder=str(self.model_dir / "encoder.onnx"),
                    decoder=str(self.model_dir / "decoder.onnx"),
                    joiner=str(self.model_dir / "joiner.onnx"),
                    num_threads=self.num_threads,
                    sample_rate=16000,
                    feature_dim=80,
                    decoding_method="greedy_search",
                    provider="cpu",
                )
            except Exception as error:
                raise SherpaSTTError(
                    f"No pude cargar el modelo sherpa-onnx desde «{self.model_dir}»: "
                    f"{type(error).__name__}: {error}"
                ) from error
            _RECOGNIZER = recognizer
            _RECOGNIZER_KEY = key
            print(
                f"[sherpa] Modelo transducer cargado desde {self.model_dir} "
                f"({self.num_threads} hilos, CPU)."
            )
            return recognizer

    def create_stream(self):
        try:
            return self.recognizer.create_stream()
        except Exception as error:
            raise SherpaSTTError(
                f"No pude iniciar un stream de reconocimiento sherpa-onnx: "
                f"{type(error).__name__}: {error}"
            ) from error

    def accept_audio(self, stream, audio):
        try:
            stream.accept_waveform(16000, audio)
            while self.recognizer.is_ready(stream):
                self.recognizer.decode_stream(stream)
        except Exception as error:
            raise SherpaSTTError(
                f"Falló el reconocimiento sherpa-onnx durante la captura: "
                f"{type(error).__name__}: {error}"
            ) from error

    def finish_stream(self, stream):
        try:
            stream.input_finished()
            while self.recognizer.is_ready(stream):
                self.recognizer.decode_stream(stream)
            resultado = self.recognizer.get_result(stream)
            return str(getattr(resultado, "text", resultado) or "").strip()
        except Exception as error:
            raise SherpaSTTError(
                f"Falló la finalización del reconocimiento sherpa-onnx: "
                f"{type(error).__name__}: {error}"
            ) from error

    def close(self):
        global _RECOGNIZER, _RECOGNIZER_KEY

        with _RECOGNIZER_LOCK:
            if _RECOGNIZER is self.recognizer:
                _RECOGNIZER = None
                _RECOGNIZER_KEY = None
            self.recognizer = None
