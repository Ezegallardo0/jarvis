"""Small adapter around pyaec's SpeexDSP echo canceller."""
import numpy as np


SAMPLE_RATE = 16_000
FRAME_SIZE = SAMPLE_RATE // 100
FILTER_LENGTH = SAMPLE_RATE * 2 // 5


class AudioAECUnavailable(RuntimeError):
    """The native AEC library cannot be loaded or configured."""


class AcousticEchoCanceller:
    def __init__(self, backend=None):
        if backend is None:
            try:
                from pyaec import Aec

                backend = Aec(
                    frame_size=FRAME_SIZE,
                    filter_length=FILTER_LENGTH,
                    sample_rate=SAMPLE_RATE,
                    enable_preprocess=True,
                )
            except (ImportError, AttributeError, OSError, RuntimeError) as error:
                raise AudioAECUnavailable(
                    f"No pude cargar pyaec/SpeexDSP: {type(error).__name__}: {error}"
                ) from error
        self._backend = backend

    @staticmethod
    def _pcm16(frame):
        senal = np.asarray(frame, dtype=np.float32).reshape(-1)
        if senal.size != FRAME_SIZE:
            raise ValueError(
                f"AEC requiere exactamente {FRAME_SIZE} muestras por canal."
            )
        return np.rint(np.clip(senal, -1.0, 1.0) * 32767).astype(np.int16)

    def process(self, near_end, far_end):
        entrada = self._pcm16(near_end)
        referencia = self._pcm16(far_end)
        limpia = self._backend.cancel_echo(entrada, referencia)
        return np.asarray(limpia, dtype=np.int16).astype(np.float32) / 32768
