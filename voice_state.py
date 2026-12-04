"""Coordinated, thread-safe state for Jarvis voice interaction."""
from enum import Enum
import threading
import time


class VoiceState(str, Enum):
    STANDBY = "STANDBY"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    SPEAKING = "SPEAKING"
    INTERRUPTED = "INTERRUPTED"
    PAUSED = "PAUSED"
    STOPPING = "STOPPING"
    DISCONNECTED = "DISCONNECTED"


_TRANSITIONS = {
    VoiceState.STANDBY: {
        VoiceState.LISTENING,
        VoiceState.PROCESSING,
        VoiceState.SPEAKING,
        VoiceState.PAUSED,
        VoiceState.DISCONNECTED,
        VoiceState.STOPPING,
    },
    VoiceState.LISTENING: {
        VoiceState.STANDBY,
        VoiceState.PROCESSING,
        VoiceState.SPEAKING,
        VoiceState.PAUSED,
        VoiceState.DISCONNECTED,
        VoiceState.STOPPING,
    },
    VoiceState.PROCESSING: {
        VoiceState.LISTENING,
        VoiceState.SPEAKING,
        VoiceState.INTERRUPTED,
        VoiceState.PAUSED,
        VoiceState.DISCONNECTED,
        VoiceState.STOPPING,
    },
    VoiceState.SPEAKING: {
        VoiceState.INTERRUPTED,
        VoiceState.LISTENING,
        VoiceState.STANDBY,
        VoiceState.PAUSED,
        VoiceState.DISCONNECTED,
        VoiceState.STOPPING,
    },
    VoiceState.INTERRUPTED: {
        VoiceState.PROCESSING,
        VoiceState.LISTENING,
        VoiceState.PAUSED,
        VoiceState.DISCONNECTED,
        VoiceState.STOPPING,
    },
    VoiceState.PAUSED: {
        VoiceState.LISTENING,
        VoiceState.STANDBY,
        VoiceState.DISCONNECTED,
        VoiceState.STOPPING,
    },
    VoiceState.DISCONNECTED: {
        VoiceState.STANDBY,
        VoiceState.LISTENING,
        VoiceState.PROCESSING,
        VoiceState.PAUSED,
        VoiceState.STOPPING,
    },
    VoiceState.STOPPING: {VoiceState.STOPPING},
}


class VoiceStateMachine:
    """Serializes state changes made by capture, response, and UI threads."""

    def __init__(self):
        self._lock = threading.Lock()
        self._state = VoiceState.STANDBY
        self._sequence = 0
        self._changed_at = time.time()

    def transition(self, state):
        nuevo = VoiceState(state)
        with self._lock:
            if nuevo == self._state:
                return self._snapshot(changed=False)
            if nuevo not in _TRANSITIONS[self._state]:
                raise ValueError(
                    f"Invalid voice-state transition: {self._state.value} -> {nuevo.value}"
                )
            self._state = nuevo
            self._sequence += 1
            self._changed_at = time.time()
            return self._snapshot(changed=True)

    def snapshot(self):
        with self._lock:
            return self._snapshot(changed=False)

    def _snapshot(self, changed):
        return {
            "state": self._state.value,
            "sequence": self._sequence,
            "changed_at": self._changed_at,
            "changed": changed,
        }
