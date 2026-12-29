"""Auto-lock logic for a single lock."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, time, timedelta
import logging

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DAYS,
    CONF_DELAY,
    CONF_DOOR_CLOSED_DELAY,
    CONF_DOOR_SENSOR,
    CONF_END_TIME,
    CONF_LOCK,
    CONF_REQUIRE_DOOR_CLOSED,
    CONF_RETRIES,
    CONF_RETRY_INTERVAL,
    CONF_START_TIME,
    EVENT_LOCK_FAILED,
    EVENT_LOCKED,
    WEEKDAYS,
)

_LOGGER = logging.getLogger(__name__)

UNLOCKED_STATES = {"unlocked", "open"}


class AutoLockController:
    """Watches one lock (and optional door sensor) and locks it when due."""

    def __init__(self, hass: HomeAssistant, entry_id: str, config: dict) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.cfg = config
        self.enabled = True
        self.next_action: datetime | None = None
        self._unsub: list[CALLBACK_TYPE] = []
        self._timer: CALLBACK_TYPE | None = None
        self._attempt = 0
        self._listeners: list[Callable[[], None]] = []

    @property
    def lock_id(self) -> str:
        return self.cfg[CONF_LOCK]

    @property
    def door_id(self) -> str | None:
        return self.cfg.get(CONF_DOOR_SENSOR)

    @staticmethod
    def _parse(value: str) -> time:
        return time.fromisoformat(value)

    def async_add_listener(self, cb: Callable[[], None]) -> None:
        self._listeners.append(cb)

    def _notify(self) -> None:
        for cb in self._listeners:
            cb()

    @callback
    def async_start(self) -> None:
        entities = [self.lock_id] + ([self.door_id] if self.door_id else [])
        self._unsub.append(
            async_track_state_change_event(self.hass, entities, self._state_changed)
        )
        start = self._parse(self.cfg[CONF_START_TIME])
        end = self._parse(self.cfg[CONF_END_TIME])
        for t in {start, end}:
            self._unsub.append(
                async_track_time_change(
                    self.hass, self._time_boundary, t.hour, t.minute, t.second
                )
            )
        self.async_evaluate()

    @callback
    def async_stop(self) -> None:
        self._cancel_timer()
        for unsub in self._unsub:
            unsub()
        self._unsub.clear()

    def _cancel_timer(self) -> None:
        if self._timer:
            self._timer()
            self._timer = None
        self.next_action = None

    @callback
    def _state_changed(self, event: Event) -> None:
        self._attempt = 0
        self.async_evaluate()

    @callback
    def _time_boundary(self, now: datetime) -> None:
        self._attempt = 0
        self.async_evaluate()

    @callback
    def async_set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        self._attempt = 0
        self.async_evaluate()

    def _window_start(self, now: datetime) -> datetime | None:
        """Return when the current active window began, or None if outside it."""
        now = dt_util.as_local(now)
        days = self.cfg.get(CONF_DAYS) or WEEKDAYS
        start = self._parse(self.cfg[CONF_START_TIME])
        end = self._parse(self.cfg[CONF_END_TIME])
        if start == end:  # all day; days filter applies to calendar day
            if WEEKDAYS[now.weekday()] not in days:
                return None
            return now.replace(hour=0, minute=0, second=0, microsecond=0)
        # A window belongs to the day it starts on (so overnight windows work).
        candidates = [now.date(), now.date() - timedelta(days=1)]
        for day in candidates:
            if WEEKDAYS[day.weekday()] not in days:
                continue
            w_start = dt_util.start_of_local_day(day).replace(
                hour=start.hour, minute=start.minute, second=start.second
            )
            w_end_day = day if end > start else day + timedelta(days=1)
            w_end = dt_util.start_of_local_day(w_end_day).replace(
                hour=end.hour, minute=end.minute, second=end.second
            )
            if w_start <= now < w_end:
                return w_start
        return None

    @callback
    def async_evaluate(self) -> None:
        """Decide whether and when to lock."""
        self._cancel_timer()
        self._notify()
        if not self.enabled:
            return
        lock = self.hass.states.get(self.lock_id)
        if lock is None or lock.state not in UNLOCKED_STATES:
            return
        now = dt_util.utcnow()
        w_start = self._window_start(now)
        if w_start is None:
            return

        due = max(lock.last_changed, w_start) + timedelta(seconds=self.cfg[CONF_DELAY])

        door = self.hass.states.get(self.door_id) if self.door_id else None
        if door is not None and door.state == STATE_ON:
            if self.cfg[CONF_REQUIRE_DOOR_CLOSED]:
                return  # re-evaluated when the door closes
        elif door is not None and door.state == STATE_OFF:
            due = max(
                due, door.last_changed + timedelta(seconds=self.cfg[CONF_DOOR_CLOSED_DELAY])
            )

        if self._attempt:
            due = max(
                due, now + timedelta(seconds=self.cfg[CONF_RETRY_INTERVAL])
            )
        self.next_action = due
        delay = max((due - now).total_seconds(), 0)
        self._timer = async_call_later(self.hass, delay, self._fire)
        self._notify()

    async def _fire(self, _now: datetime) -> None:
        self._timer = None
        self.next_action = None
        lock = self.hass.states.get(self.lock_id)
        if not self.enabled or lock is None or lock.state not in UNLOCKED_STATES:
            return
        door = self.hass.states.get(self.door_id) if self.door_id else None
        if (
            door is not None
            and door.state == STATE_ON
            and self.cfg[CONF_REQUIRE_DOOR_CLOSED]
        ):
            return
        if self._window_start(dt_util.utcnow()) is None:
            return

        self._attempt += 1
        _LOGGER.debug("Auto-locking %s (attempt %s)", self.lock_id, self._attempt)
        try:
            await self.hass.services.async_call(
                "lock", "lock", {"entity_id": self.lock_id}, blocking=True
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Failed to lock %s: %s", self.lock_id, err)

        lock = self.hass.states.get(self.lock_id)
        if lock is not None and lock.state not in UNLOCKED_STATES:
            self.hass.bus.async_fire(
                EVENT_LOCKED, {"entity_id": self.lock_id, "attempts": self._attempt}
            )
            self._attempt = 0
            return
        if self._attempt > self.cfg[CONF_RETRIES]:
            self.hass.bus.async_fire(
                EVENT_LOCK_FAILED,
                {"entity_id": self.lock_id, "attempts": self._attempt},
            )
            self._attempt = 0
            return
        # Still unlocked (or state not yet updated): retry after the interval.
        self.async_evaluate()
