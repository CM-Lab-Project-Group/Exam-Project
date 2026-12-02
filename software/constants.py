from enum import IntEnum

class PacketType(IntEnum):
    ACK = 0
    HEARTBEAT = 1
    HEARTBEAT_RESPONSE = 2
    DECIBLES_UPDATE = 3
    TRIGGER_CAMERA = 4
    SOUND_THRESHOLD_UPDATE = 5
    EVENT = 6
    ERROR = 7
    RESET = 8

class EventType(IntEnum):
    CAMERA = 0
    RECORDING = 1

class State(IntEnum):
    OFF = 0
    ON = 1

class ErrorCode(IntEnum):
    INVALID_JSON = 0
    NOT_AN_OBJECT = 1
    MISSING_KEY = 2
    INVALID_VALUE = 3
    UNKNOWN_PACKET_TYPE = 4
    LOCKDOWN = 5
    EMERGENCY = 6

class Severity(IntEnum):  # lowest value of each band
    OK = 0
    MINOR = 1
    SERIOUS = 50
    CRITICAL = 90
    EMERGENCY = 100

class Timing(IntEnum):
    HEARTBEAT_INTERVAL_S = 5
    ACK_TIMEOUT_MS = 500
    MAX_RETRIES = 3
    MISSED_HEARTBEATS_LIMIT = 3
    LOCKDOWN_TIMEOUT_S = 15
    ERROR_MIN_INTERVAL_S = 1
    EMERGENCY_REPEAT_S = 1
    PACKET_ID_MODULO = 65536


def next_id(packet_id: int) -> int:
    return (packet_id + 1) % Timing.PACKET_ID_MODULO


def name_of(cls: type[IntEnum], value: int) -> str:
    """Turn a number back into its name for log messages."""
    try:
        return cls(value).name
    except ValueError:
        return f"UNKNOWN ({value})"