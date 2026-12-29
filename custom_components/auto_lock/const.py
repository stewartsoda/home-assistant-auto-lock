"""Constants for Auto Lock."""

DOMAIN = "auto_lock"
PLATFORMS = ["switch"]

CONF_LOCK = "lock_entity"
CONF_DOOR_SENSOR = "door_sensor"
CONF_DELAY = "unlock_delay"
CONF_DOOR_CLOSED_DELAY = "door_closed_delay"
CONF_REQUIRE_DOOR_CLOSED = "require_door_closed"
CONF_START_TIME = "start_time"
CONF_END_TIME = "end_time"
CONF_DAYS = "days"
CONF_RETRIES = "retries"
CONF_RETRY_INTERVAL = "retry_interval"

DEFAULT_DELAY = 300
DEFAULT_DOOR_CLOSED_DELAY = 10
DEFAULT_START = "00:00:00"
DEFAULT_END = "00:00:00"  # start == end means all day
DEFAULT_RETRIES = 3
DEFAULT_RETRY_INTERVAL = 30
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

EVENT_LOCK_FAILED = f"{DOMAIN}_failed"
EVENT_LOCKED = f"{DOMAIN}_locked"
