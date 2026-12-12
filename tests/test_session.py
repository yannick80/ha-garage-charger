"""Tests for the Garage Charger session logic, config flow and card serving."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util

from custom_components.garage_charger.const import DOMAIN

STATUS = "sensor.al_ev_charger_status"
STOP = "button.al_stop_charging"
ENERGY = "sensor.wallbox_total_active_energy"
KWH = {"unit_of_measurement": "kWh"}
FULL = {
    "status_entity": STATUS,
    "start_button": "button.al_start_charging",
    "stop_button": STOP,
    "power_entity": "sensor.wallbox_total_active_power",
    "energy_entity": ENERGY,
}


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations):
    yield


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    hass.states.async_set(STATUS, "available")
    hass.states.async_set(STOP, "unknown")
    hass.states.async_set(ENERGY, "100.0", KWH)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Garage",
        data={"status_entity": STATUS, "stop_button": STOP, "energy_entity": ENERGY},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _vals(hass):
    return (
        hass.states.get("sensor.garage_ladedauer").state,
        hass.states.get("sensor.garage_geladen").state,
    )


def _last(hass):
    """Energy, minutes of the last session."""
    state = hass.states.get("sensor.garage_letzter_ladevorgang")
    return state.state, state.attributes.get("duration_minutes")


async def _status(hass, s):
    hass.states.async_set(STATUS, s)
    await hass.async_block_till_done()


async def _energy(hass, v):
    hass.states.async_set(ENERGY, str(v), KWH)
    await hass.async_block_till_done()


async def _tick(hass, freezer, minutes):
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_full_session_with_background_pause(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    await _setup(hass)
    assert _vals(hass) == ("0", "0.0")

    await _status(hass, "preparing")
    await _status(hass, "charging")              # after Start
    await _tick(hass, freezer, 30)
    await _energy(hass, 103.5)
    assert _vals(hass) == ("30", "3.5")

    # wallbox pauses in the background (not enough PV): time stops
    await _status(hass, "suspended_evse")
    await _tick(hass, freezer, 20)
    assert _vals(hass) == ("30", "3.5")

    # sun is back: same session continues
    await _status(hass, "charging")
    await _tick(hass, freezer, 15)
    await _energy(hass, 105.0)
    assert _vals(hass) == ("45", "5.0")

    # cloud dropout does not break the session
    await _status(hass, "unavailable")
    await _status(hass, "charging")
    await _tick(hass, freezer, 5)
    assert _vals(hass)[0] == "50"


async def test_stop_resets(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 10)
    await _energy(hass, 102)
    assert _vals(hass) == ("10", "2.0")

    hass.states.async_set(STOP, "2026-11-17T19:00:00+00:00")  # button pressed
    await hass.async_block_till_done()
    assert _vals(hass) == ("0", "0.0")

    # next charging starts a fresh session
    await _status(hass, "suspended_ev")
    await _status(hass, "charging")
    await _tick(hass, freezer, 3)
    await _energy(hass, 102.5)
    assert _vals(hass) == ("3", "0.5")


async def test_unplug_resets(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 60)
    await _energy(hass, 110)
    assert _vals(hass) == ("60", "10.0")

    await _status(hass, "available")          # unplugged without Stop
    assert _vals(hass) == ("0", "0.0")
    assert hass.states.get("sensor.garage_ladedauer").attributes["phase"] == "idle"
    await _energy(hass, 110.5)                # late meter update: no session, ignored
    assert _vals(hass) == ("0", "0.0")

    # new car, new session
    await _status(hass, "preparing")
    await _status(hass, "charging")
    await _tick(hass, freezer, 1)
    await _energy(hass, 111)
    assert _vals(hass) == ("1", "0.5")


async def test_unplug_resets_from_pause_and_after_dropout(hass: HomeAssistant, freezer) -> None:
    await _setup(hass)
    for before_unplug in ("suspended_evse", "unavailable"):
        await _status(hass, "charging")
        await _tick(hass, freezer, 5)
        await _status(hass, before_unplug)
        assert _vals(hass)[0] == "5"
        await _status(hass, "available")
        assert _vals(hass) == ("0", "0.0")


async def test_unplugged_while_integration_was_down(hass: HomeAssistant, freezer) -> None:
    entry = await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 5)
    await _energy(hass, 101)
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_set(STATUS, "available")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _vals(hass) == ("0", "0.0")


async def test_daily_counter_reset_at_midnight(hass: HomeAssistant, freezer) -> None:
    """Alpha's EV counter goes unknown and restarts at 0 every night."""
    await _setup(hass)
    await _energy(hass, 5.0)
    await _status(hass, "charging")
    await _energy(hass, 8.0)
    assert _vals(hass)[1] == "3.0"
    await _status(hass, "suspended_evse")     # car stays plugged in overnight
    for state, expected in (("unknown", "3.0"), (0.0, "3.0"), (0.5, "3.5")):
        await _energy(hass, state)
        assert _vals(hass)[1] == expected
    await _status(hass, "charging")
    await _energy(hass, 9.0)
    assert _vals(hass)[1] == "12.0"


async def test_meter_dropout_keeps_value(hass: HomeAssistant, freezer) -> None:
    await _setup(hass)
    await _status(hass, "charging")
    await _energy(hass, 102)
    for bad in ("unavailable", "unknown", "nan"):
        await _energy(hass, bad)
        assert _vals(hass)[1] == "2.0"
    await _energy(hass, 103)                  # energy during the dropout counts
    assert _vals(hass)[1] == "3.0"


async def test_meter_unavailable_at_session_start(hass: HomeAssistant, freezer) -> None:
    """The meter's total must not be counted as charged energy."""
    await _setup(hass)
    await _energy(hass, "unavailable")
    await _status(hass, "charging")
    await _energy(hass, 100)
    assert _vals(hass)[1] == "0.0"
    await _energy(hass, 101.5)
    assert _vals(hass)[1] == "1.5"


async def test_small_meter_dip_is_not_a_reset(hass: HomeAssistant, freezer) -> None:
    await _setup(hass)
    await _status(hass, "charging")
    for value, expected in ((102, "2.0"), (101.99, "2.0"), (102, "2.0"), (102.5, "2.5")):
        await _energy(hass, value)
        assert _vals(hass)[1] == expected


@pytest.mark.parametrize(
    ("phase", "status", "expected"),
    [("active", "charging", "3.0"), ("ended", "preparing", "0.0")],
)
async def test_stored_session_of_1_3_0_is_migrated(
    hass: HomeAssistant, hass_storage, phase, status, expected
) -> None:
    hass.states.async_set(STATUS, status)
    hass.states.async_set(STOP, "unknown")
    hass.states.async_set(ENERGY, "103", KWH)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Garage",
        data={"status_entity": STATUS, "stop_button": STOP, "energy_entity": ENERGY},
    )
    entry.add_to_hass(hass)
    key = f"{DOMAIN}.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {
            "phase": phase,
            "energy_start": 100.0,
            "energy_end": 102.0,
            "seconds": 600.0,
            "charging_since": None,
        },
    }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _vals(hass) == ("10" if phase == "active" else "0", expected)
    # a finished session of 1.3.0 becomes the last session
    assert _last(hass) == (("unknown", None) if phase == "active" else ("2.0", 10))


async def test_replay_of_a_real_cloudy_session(hass: HomeAssistant, freezer) -> None:
    """Recorded Alpha ESS cloud data: pauses, a late meter, then unplugged."""
    await _setup(hass)
    await _energy(hass, 0.63)
    last = 0
    for second, kind, value, expected in (
        (0, "status", "preparing", "0.0"),
        (107, "status", "suspended_evse", "0.0"),
        (242, "status", "charging", "0.0"),
        (363, "status", "suspended_evse", "0.0"),
        (675, "energy", 0.84, "0.21"),
        (1073, "status", "charging", "0.21"),
        (1546, "status", "suspended_evse", "0.21"),
        (1668, "energy", 1.11, "0.48"),
        (1913, "energy", 1.37, "0.74"),
        (2240, "status", "charging", "0.74"),
        (2371, "status", "suspended_evse", "0.74"),
        (2478, "energy", 1.5, "0.87"),
        (2791, "energy", 1.7, "1.07"),
        (2862, "status", "charging", "1.07"),
        (2962, "status", "suspended_evse", "1.07"),
    ):
        freezer.tick(timedelta(seconds=second - last))
        last = second
        await (_status if kind == "status" else _energy)(hass, value)
        assert _vals(hass)[1] == expected
    assert _vals(hass) == ("13", "1.07")
    await _status(hass, "available")
    assert _vals(hass) == ("0", "0.0")
    assert _last(hass) == ("1.07", 13)
    freezer.tick(timedelta(minutes=6))        # the cloud meter reports the rest
    await _energy(hass, 1.77)
    assert _last(hass) == ("1.14", 13)
    assert _vals(hass) == ("0", "0.0")


async def test_last_session_on_unplug_and_stop(hass: HomeAssistant, freezer) -> None:
    await _setup(hass)
    assert _last(hass) == ("unknown", None)

    start = dt_util.utcnow()
    await _status(hass, "charging")
    await _tick(hass, freezer, 30)
    await _energy(hass, 104)
    assert _last(hass) == ("unknown", None)   # still running
    await _status(hass, "available")
    assert _last(hass) == ("4.0", 30)
    attrs = hass.states.get("sensor.garage_letzter_ladevorgang").attributes
    assert attrs["started"] == dt_util.as_local(start).isoformat(timespec="seconds")
    assert attrs["ended"] == dt_util.as_local(start + timedelta(minutes=30)).isoformat(timespec="seconds")

    await _status(hass, "charging")
    await _tick(hass, freezer, 10)
    await _energy(hass, 105)
    assert _last(hass) == ("4.0", 30)         # kept while the next one runs
    hass.states.async_set(STOP, "2026-11-17T19:00:00+00:00")
    await hass.async_block_till_done()
    assert _vals(hass) == ("0", "0.0")
    assert _last(hass) == ("1.0", 10)


async def test_last_session_ignores_energy_that_is_not_its_own(
    hass: HomeAssistant, freezer
) -> None:
    await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 10)
    await _energy(hass, 101)
    await _status(hass, "available")
    await _status(hass, "charging")           # next car: energy belongs to it
    await _energy(hass, 102)
    assert (_vals(hass)[1], _last(hass)[0]) == ("1.0", "1.0")
    await _status(hass, "available")
    await _tick(hass, freezer, 11)            # too late to belong to the session
    await _energy(hass, 103)
    assert _last(hass)[0] == "1.0"


async def test_last_session_not_replaced_by_a_blip(hass: HomeAssistant, freezer) -> None:
    await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 10)
    await _energy(hass, 101)
    await _status(hass, "available")
    await _status(hass, "charging")
    freezer.tick(timedelta(seconds=20))
    await _status(hass, "available")
    assert _last(hass) == ("1.0", 10)


async def test_last_session_survives_restart(hass: HomeAssistant, freezer) -> None:
    entry = await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 10)
    await _energy(hass, 101)
    await _status(hass, "available")
    before = hass.states.get("sensor.garage_letzter_ladevorgang").attributes
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _last(hass) == ("1.0", 10)
    assert hass.states.get("sensor.garage_letzter_ladevorgang").attributes == before


async def test_button_coming_online_is_not_a_press(hass: HomeAssistant, freezer) -> None:
    await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 10)
    hass.states.async_set(STOP, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(STOP, "2026-11-17T18:00:00+00:00")
    await hass.async_block_till_done()
    assert _vals(hass)[0] == "10"


async def test_wh_energy_unit(hass: HomeAssistant, freezer) -> None:
    await _setup(hass)
    hass.states.async_set(ENERGY, "100000", {"unit_of_measurement": "Wh"})
    await _status(hass, "charging")
    hass.states.async_set(ENERGY, "102500", {"unit_of_measurement": "Wh"})
    await hass.async_block_till_done()
    assert _vals(hass)[1] == "2.5"


async def test_session_survives_restart(hass: HomeAssistant, freezer) -> None:
    entry = await _setup(hass)
    await _status(hass, "charging")
    await _tick(hass, freezer, 20)
    await _energy(hass, 104)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _tick(hass, freezer, 10)
    assert _vals(hass) == ("30", "4.0")


async def test_config_flow(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Garage", **FULL},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Garage"
    assert result["data"] == FULL


async def test_options_flow_adds_missing_entities(hass: HomeAssistant) -> None:
    """Pre-release entries lack start button and power sensor."""
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(result["flow_id"], FULL)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == FULL


