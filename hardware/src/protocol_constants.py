class PacketType:
    ACK = 0
    HEARTBEAT = 1
    HEARTBEAT_RESPONSE = 2
    DECIBLES_UPDATE = 3
    TRIGGER_CAMERA = 4
    SOUND_THRESHOLD_UPDATE = 5
    EVENT = 6
    ERROR = 7
    RESET = 8

class EventType:
    CAMERA = 0
    RECORDING = 1

class State:
    OFF = 0
    ON = 1

class ErrorCode:
    INVALID_JSON = 0
    NOT_AN_OBJECT = 1
    MISSING_KEY = 2
    INVALID_VALUE = 3
    UNKNOWN_PACKET_TYPE = 4
    LOCKDOWN = 5
    EMERGENCY = 6

class Severity:  # lowest value of each band
    OK = 0
    MINOR = 1
    SERIOUS = 50
    CRITICAL = 90
    EMERGENCY = 100

class Timing:
    HEARTBEAT_INTERVAL_S = 5
    ACK_TIMEOUT_S = 0.5
    MAX_RETRIES = 3
    MISSED_HEARTBEATS_LIMIT = 3
    LOCKDOWN_TIMEOUT_S = 15
    ERROR_MIN_INTERVAL_S = 1
    EMERGENCY_REPEAT_S = 1
    PACKET_ID_MODULO = 65536


def next_id(packet_id):
    return (packet_id + 1) % Timing.PACKET_ID_MODULO


def name_of(cls, value):
    """Turn a number back into its name for log messages."""
    for name in dir(cls):
        if not name.startswith("_") and getattr(cls, name) == value:
            return name
    return str(value)
