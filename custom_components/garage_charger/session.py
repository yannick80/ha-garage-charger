"""Charging session tracker.

Rules
-----
* A session starts with the first change to ``charging`` while no session is
  active (i.e. after Start).
* Background pauses (wallbox stops for lack of PV, car pauses) keep the
  session; the duration only counts time actually spent charging.
* Pressing the Stop button (from anywhere) or unplugging the car resets
  everything to zero.
* Energy is summed up from the increases of the meter. Meters may restart at
  zero (the Alpha ESS EV counter does so every night) or drop out for a while.
* A finished session is kept as the last session. Cloud meters lag a few
  minutes, so it still takes late energy until the next session starts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
import logging
import math
from typing import Any

from homeassistant.const import UnitOfEnergy
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    IGNORED_STATES,
    PHASE_ACTIVE,
    PHASE_IDLE,
    SIGNAL_UPDATE,
    STATUS_AVAILABLE,
    STATUS_CHARGING,
)

_LOGGER = logging.getLogger(__name__)
STORAGE_VERSION = 1
SAVE_DELAY = 1
METER_SAVE_DELAY = 30  # fast meters must not write to disk every second
# A drop below this share of the last reading is a restarted counter. Smaller
# dips are noise (same rule as Home Assistant's total_increasing).
METER_RESET_RATIO = 0.9
LATE_METER_SECONDS = 600
MIN_SESSION_SECONDS = 60  # shorter sessions without energy are status blips


@dataclass
class SessionData:
    """Persisted session state."""

    phase: str = PHASE_IDLE
    energy: float = 0.0  # kWh charged so far
    last_meter: float | None = None  # kWh, last reading included in energy
    seconds: float = 0.0
    charging_since: float | None = None  # UTC timestamp
    started: float | None = None  # UTC timestamp

    @classmethod
    def from_storage(cls, stored: dict[str, Any]) -> SessionData:
        """Load stored data, including the format up to 1.3.0."""
        if "energy_start" not in stored:
            return cls(**{k: v for k, v in stored.items() if k != "last"})
        if stored.get("phase") != PHASE_ACTIVE:
            return cls()
        return cls(
            phase=PHASE_ACTIVE,
            last_meter=stored["energy_start"],
            seconds=stored["seconds"],
            charging_since=stored["charging_since"],
        )


@dataclass
class LastSession:
    """Persisted result of the last finished session."""

    energy: float
    seconds: float
    last_meter: float | None = None
    started: float | None = None  # UTC timestamp, unknown for sessions of 1.3.0
    ended: float | None = None

    @classmethod
    def from_storage(cls, stored: dict[str, Any]) -> LastSession | None:
        """Load stored data; a finished session of 1.3.0 counts as well."""
        if last := stored.get("last"):
            return cls(**last)
        if stored.get("phase") == "ended":
            energy = max(stored["energy_end"] - stored["energy_start"], 0.0)
            return cls(energy=energy, seconds=stored["seconds"])
        return None


def _add_reading(target: SessionData | LastSession, now: float) -> bool:
    """Add what the meter counted since the last reading."""
    last = target.last_meter
    if last is None:
        target.last_meter = now
    elif now < last * METER_RESET_RATIO:
        target.energy += now  # counter restarted at zero
        target.last_meter = now
    elif now > last:
        target.energy += now - last
        target.last_meter = now
    else:
        return False
    return True


class ChargingSession:
    """Tracks one wallbox's charging session."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        status_entity: str,
        stop_button: str,
        energy_entity: str,
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.status_entity = status_entity
        self.stop_button = stop_button
        self.energy_entity = energy_entity
        self.data = SessionData()
        self.last: LastSession | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}"
        )
        self._unsubs: list[Callable[[], None]] = []

    # ------------------------------------------------------------ lifecycle --
    async def async_start(self) -> None:
        """Restore state and start listening."""
        if stored := await self._store.async_load():
            try:
                self.data = SessionData.from_storage(stored)
                self.last = LastSession.from_storage(stored)
            except (KeyError, TypeError):
                _LOGGER.warning("Ignoring incompatible stored session data")

        # HA was down: we cannot know how long it kept charging, so an open
        # interval is only kept when the charger is still charging now.
        if self.data.charging_since is not None and not self._is_charging():
            self.data.charging_since = None
            self._save()
        self._count_energy()

        status = self.hass.states.get(self.status_entity)
        if status is not None and status.state == STATUS_AVAILABLE:
            self._end_session()  # unplugged while we were not running
            self._save()

        self._unsubs.append(
            async_track_state_change_event(
                self.hass, [self.status_entity], self._on_status
            )
        )
        self._unsubs.append(
            async_track_state_change_event(self.hass, [self.stop_button], self._on_stop)
        )
        self._unsubs.append(
            async_track_state_change_event(
                self.hass, [self.energy_entity], self._on_energy
            )
        )

    @callback
    def async_stop(self) -> None:
        """Stop listening."""
        while self._unsubs:
            self._unsubs.pop()()

    async def async_flush(self) -> None:
        """Write the current state now, so a reload continues from it."""
        await self._store.async_save(self._to_storage())

    # -------------------------------------------------------------- values --
    @property
    def energy_kwh(self) -> float:
        """Energy charged in the current session."""
        return self.data.energy

    @property
    def duration_minutes(self) -> int:
        """Minutes spent actually charging in the current session."""
        seconds = self.data.seconds
        if self.data.charging_since is not None:
            seconds += dt_util.utcnow().timestamp() - self.data.charging_since
        return int(max(seconds, 0) // 60)

    @property
    def is_charging(self) -> bool:
        """True while the open charging interval runs."""
        return self.data.charging_since is not None

    # ------------------------------------------------------------- helpers --
    def _is_charging(self) -> bool:
        state = self.hass.states.get(self.status_entity)
        return state is not None and state.state == STATUS_CHARGING

    def _energy_now(self) -> float | None:
        state = self.hass.states.get(self.energy_entity)
        if state is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        if not math.isfinite(value):
            return None
        unit = state.attributes.get("unit_of_measurement")
        if unit == UnitOfEnergy.WATT_HOUR:
            value /= 1000
        elif unit == UnitOfEnergy.MEGA_WATT_HOUR:
            value *= 1000
        return value

    def _count_energy(self) -> bool:
        """Add a new meter reading to the session it belongs to."""
        now = self._energy_now()
        if now is None:
            return False  # dropout: keep the value, catch up with the next reading
        if self.data.phase == PHASE_ACTIVE:
            return _add_reading(self.data, now)
        last = self.last
        if (
            last is not None
            and last.ended is not None
            and dt_util.utcnow().timestamp() - last.ended <= LATE_METER_SECONDS
        ):
            return _add_reading(last, now)
        return False

    def _end_session(self) -> None:
        """Keep the result as the last session and start over."""
        self._close_interval()
        data = self.data
        if data.phase == PHASE_ACTIVE and (
            data.energy > 0 or data.seconds >= MIN_SESSION_SECONDS
        ):
            self.last = LastSession(
                energy=data.energy,
                seconds=data.seconds,
                last_meter=data.last_meter,
                started=data.started,
                ended=dt_util.utcnow().timestamp(),
            )
        self.data = SessionData()

    def _to_storage(self) -> dict[str, Any]:
        return {**asdict(self.data), "last": asdict(self.last) if self.last else None}

    def _save(self, delay: float = SAVE_DELAY) -> None:
        self._store.async_delay_save(self._to_storage, delay)

    def _notify(self) -> None:
        self._save()
        async_dispatcher_send(self.hass, SIGNAL_UPDATE.format(self.entry_id))

    def _close_interval(self) -> None:
        if self.data.charging_since is not None:
            self.data.seconds += max(
                dt_util.utcnow().timestamp() - self.data.charging_since, 0
            )
            self.data.charging_since = None

    # ------------------------------------------------------------ handlers --
    @callback
    def _on_stop(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        if new is None or new.state == "unavailable":
            return
        if old is None or old.state == "unavailable":
            return  # entity added / came back online (e.g. at startup), not a press
        _LOGGER.debug("Stop pressed – resetting session")
        self._end_session()
        self._notify()

    @callback
    def _on_status(self, event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        if new is None or new.state in IGNORED_STATES:
            return
        to = new.state

        if to == STATUS_CHARGING:
            if self.data.phase != PHASE_ACTIVE:
                self.data = SessionData(
                    phase=PHASE_ACTIVE,
                    last_meter=self._energy_now(),
                    started=dt_util.utcnow().timestamp(),
                )
            if self.data.charging_since is None:
                self.data.charging_since = dt_util.utcnow().timestamp()
        elif to == STATUS_AVAILABLE:
            self._end_session()  # unplugged
        else:
            self._close_interval()
        self._notify()

    @callback
    def _on_energy(self, event: Event[EventStateChangedData]) -> None:
        if self._count_energy():
            self._save(METER_SAVE_DELAY)
            async_dispatcher_send(self.hass, SIGNAL_UPDATE.format(self.entry_id))
