"""Tests for ignoring water test results that are too old."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.poolchem.const import (
    CONF_ENABLE_DOSE_BORATES,
    CONF_ENABLE_DOSE_SALT,
    CONF_LIVE_READINGS,
    CONF_MAX_TEST_AGE_DAYS,
    CONF_TARGET_PH,
    CONF_TEST_TIME_ENTITY,
    DOMAIN,
    TEST_READINGS,
)
from custom_components.poolchem.coordinator import PoolChemCoordinator
from custom_components.poolchem.diagnostics import async_get_config_entry_diagnostics

TEST_TIME = "sensor.water_test_time"
STATUS = "sensor.salt_pool_reading_status"
CHLORINE = "sensor.salt_pool_chlorine_dose"
SALT = "sensor.salt_pool_salt_dose"
DOSES = [
    f"sensor.salt_pool_{key}_dose"
    for key in (
        "acid",
        "chlorine",
        "baking_soda",
        "calcium",
        "stabilizer",
        "salt",
        "borates",
    )
]
INDICES = [f"sensor.salt_pool_{key}" for key in ("csi", "lsi", "fc_cya_ratio")]


def set_test_age(hass: HomeAssistant, age: timedelta) -> None:
    """Set the time of the last water test."""
    hass.states.async_set(TEST_TIME, (dt_util.utcnow() - age).isoformat())


async def setup_pool(
    hass: HomeAssistant, data: dict[str, Any], **options: Any
) -> MockConfigEntry:
    """Set up a saltwater pool with all dose sensors."""
    hass.states.async_set("sensor.pool_ph", "7.8")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={**data, "borates_entity": "sensor.pool_borates"},
        options={
            CONF_ENABLE_DOSE_SALT: True,
            CONF_ENABLE_DOSE_BORATES: True,
            **options,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def states(hass: HomeAssistant, entity_ids: list[str]) -> set[str]:
    """Return the distinct states, and fail if an entity doesn't exist."""
    found = [hass.states.get(entity_id) for entity_id in entity_ids]
    assert None not in found
    return {state.state for state in found if state is not None}


def status(hass: HomeAssistant) -> str:
    """Return the state of the reading status sensor."""
    return states(hass, [STATUS]).pop()


@pytest.mark.parametrize(
    ("age", "options", "used"),
    [
        (timedelta(hours=-1), {}, True),  # Clocks may differ a little
        (timedelta(days=3, seconds=-1), {}, True),
        (timedelta(days=3), {}, False),
        (timedelta(days=60), {}, False),
        (timedelta(days=6), {CONF_MAX_TEST_AGE_DAYS: 7}, True),
        (timedelta(days=7), {CONF_MAX_TEST_AGE_DAYS: 7}, False),
    ],
)
async def test_old_test_gives_no_dose(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
    age: timedelta,
    options: dict[str, Any],
    used: bool,
) -> None:
    """A test result older than the limit gives no dose and no index."""
    set_test_age(hass, age)
    await setup_pool(
        hass,
        {**mock_config_entry_data_saltwater, "tds_entity": "sensor.pool_tds"},
        **{CONF_TEST_TIME_ENTITY: TEST_TIME},
        **options,
    )

    if used:
        assert STATE_UNAVAILABLE not in states(hass, DOSES + INDICES)
        assert status(hass) == "ok"
        return

    assert states(hass, DOSES + INDICES) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_too_old"
    # The user can see what is missing and when the water was tested
    state = hass.states.get(STATUS)
    assert state is not None
    assert state.attributes["unused_readings"] == [
        "pH",
        "FC",
        "TA",
        "CH",
        "CYA",
        "salt",
        "TDS",
        "borates",
    ]
    assert state.attributes["last_tested"] == (dt_util.utcnow() - age).isoformat()


async def test_test_gets_old_and_is_repeated(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """Doses disappear at the limit without any sensor change, and come back."""
    set_test_age(hass, timedelta(days=2))
    await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{CONF_TEST_TIME_ENTITY: TEST_TIME},
    )
    assert STATE_UNAVAILABLE not in states(hass, DOSES)

    freezer.tick(timedelta(days=1, seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert states(hass, DOSES) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_too_old"

    # Same readings, new test
    set_test_age(hass, timedelta(0))
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=30))  # Refresh cooldown
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert STATE_UNAVAILABLE not in states(hass, DOSES)
    assert status(hass) == "ok"


@pytest.mark.parametrize(
    "value",
    [
        STATE_UNKNOWN,
        STATE_UNAVAILABLE,
        "yesterday",
        "10:30:00",
        "2026-13-45T00:00:00+00:00",
        "9999-12-31T23:59:59+00:00",
        "0001-01-01T00:00:00+14:00",
        None,
    ],
)
async def test_invalid_test_time_gives_no_dose(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
    value: str | None,
) -> None:
    """Without a usable test time, the age is unknown and nothing is used."""
    if value is not None:
        hass.states.async_set(TEST_TIME, value)
    await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{CONF_TEST_TIME_ENTITY: TEST_TIME},
    )

    assert states(hass, DOSES + INDICES) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_time_invalid"


async def test_future_test_time_stays_wrong(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """A wrong clock doesn't make an old test count as new when that date comes."""

    async def recalculate(after: timedelta) -> None:
        """Let time pass, and change a reading so that everything is calculated."""
        freezer.tick(after)
        async_fire_time_changed(hass)
        hass.states.async_set("sensor.pool_ph", str(7.7 + after.days / 1000))
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=30))  # Refresh cooldown
        async_fire_time_changed(hass)
        await hass.async_block_till_done()

    set_test_age(hass, timedelta(hours=-1, seconds=-1))
    wrong_time = hass.states.get(TEST_TIME)
    assert wrong_time is not None
    entry = await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{CONF_TEST_TIME_ENTITY: TEST_TIME},
    )
    assert status(hass) == "test_time_invalid"

    await recalculate(timedelta(days=1))
    assert states(hass, DOSES + INDICES) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_time_invalid"

    # The entity goes offline and comes back with the same time
    hass.states.async_set(TEST_TIME, STATE_UNAVAILABLE)
    await recalculate(timedelta(minutes=1))
    hass.states.async_set(TEST_TIME, wrong_time.state)
    await recalculate(timedelta(minutes=2))
    assert status(hass) == "test_time_invalid"

    # Changing any setting or target reloads the integration
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_TARGET_PH: 7.4}
    )
    await hass.async_block_till_done()
    assert states(hass, DOSES + INDICES) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_time_invalid"

    # A new test with the right time is used
    set_test_age(hass, timedelta(0))
    await recalculate(timedelta(minutes=3))
    assert STATE_UNAVAILABLE not in states(hass, DOSES)
    assert status(hass) == "ok"

    # Losing the test time later removes the doses again
    hass.states.async_remove(TEST_TIME)
    await recalculate(timedelta(minutes=4))
    assert states(hass, DOSES + INDICES) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_time_invalid"


async def test_unload_stops_the_timer_and_diagnostics_show_the_time(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """Nothing keeps running after unload, and diagnostics help to find a wrong time."""
    set_test_age(hass, timedelta(days=1))
    entry = await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{CONF_TEST_TIME_ENTITY: TEST_TIME},
    )
    state = hass.states.get(TEST_TIME)
    assert state is not None
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics["test_time_state"] == state.state
    assert diagnostics["data"]["reading_status"] == "ok"

    coordinator = entry.runtime_data
    assert coordinator._cancel_test_timer is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert coordinator._cancel_test_timer is None


async def test_input_datetime_uses_local_time(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """A date and time helper has no time zone: it is Home Assistant's own."""
    await hass.config.async_set_time_zone("Pacific/Honolulu")  # UTC-10
    freezer.move_to("2026-06-10T20:00:00+00:00")
    # 2 days and 23 hours ago in Honolulu. Read as UTC, it would be too old.
    hass.states.async_set("input_datetime.tested", "2026-06-07 11:00:00")
    await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{CONF_TEST_TIME_ENTITY: "input_datetime.tested"},
    )

    assert STATE_UNAVAILABLE not in states(hass, DOSES)
    state = hass.states.get(STATUS)
    assert state is not None
    assert state.attributes["last_tested"] == "2026-06-07T21:00:00+00:00"


async def test_live_readings_stay_in_use(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """Readings marked as live don't depend on the test. pH alone gives no dose."""
    set_test_age(hass, timedelta(days=60))
    await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{
            CONF_TEST_TIME_ENTITY: TEST_TIME,
            CONF_LIVE_READINGS: ["ph_entity", "fc_entity", "salt_entity"],
        },
    )

    assert STATE_UNAVAILABLE not in states(hass, [CHLORINE, SALT])
    others = [entity_id for entity_id in DOSES if entity_id not in (CHLORINE, SALT)]
    assert states(hass, others + INDICES) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_too_old"


async def test_missing_reading_is_named(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """The status also explains a reading that is offline or not plausible."""
    set_test_age(hass, timedelta(0))
    hass.states.async_set("sensor.pool_ta", "0")
    await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{CONF_TEST_TIME_ENTITY: TEST_TIME},
    )

    assert status(hass) == "reading_missing"
    state = hass.states.get(STATUS)
    assert state is not None
    assert state.attributes["unused_readings"] == ["TA"]


async def test_existing_pool_is_unchanged_but_notified(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """Without a test time, doses stay as they were and a repair issue says so."""
    entry = await setup_pool(hass, mock_config_entry_data_saltwater)
    issue_id = f"test_time_not_set_{entry.entry_id}"
    issues = ir.async_get(hass)

    assert STATE_UNAVAILABLE not in states(hass, DOSES + INDICES)
    assert status(hass) == "test_age_unknown"
    assert issues.async_get_issue(DOMAIN, issue_id) is not None

    # Setting the test time solves it, and so does marking every reading as live
    set_test_age(hass, timedelta(0))
    for solution in (
        {CONF_TEST_TIME_ENTITY: TEST_TIME},
        {CONF_LIVE_READINGS: TEST_READINGS},
    ):
        hass.config_entries.async_update_entry(entry, options=solution)
        await hass.async_block_till_done()
        assert issues.async_get_issue(DOMAIN, issue_id) is None
        assert status(hass) == "ok"

        hass.config_entries.async_update_entry(entry, options={})
        await hass.async_block_till_done()
        assert issues.async_get_issue(DOMAIN, issue_id) is not None

    await hass.config_entries.async_remove(entry.entry_id)
    assert issues.async_get_issue(DOMAIN, issue_id) is None


async def test_another_sensor_is_not_live(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """A live chlorine probe that is replaced by a helper counts as a test result."""
    set_test_age(hass, timedelta(days=60))
    entry = await setup_pool(
        hass,
        mock_config_entry_data_saltwater,
        **{
            CONF_TEST_TIME_ENTITY: TEST_TIME,
            CONF_LIVE_READINGS: ["ph_entity", "fc_entity"],
        },
    )
    assert states(hass, [CHLORINE]) != {STATE_UNAVAILABLE}
    hass.states.async_set("input_number.fc", "1.0")

    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            key: entry.data[key]
            for key in ("pool_name", "volume_gallons", "pool_type", "surface_type")
        },
    )
    assert result["step_id"] == "reconfigure_entities"
    # The update listener reloads the pool. A second reload would be too many.
    with patch(
        "custom_components.poolchem.PoolChemCoordinator", wraps=PoolChemCoordinator
    ) as coordinator:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={
                **{key: value for key, value in entry.data.items() if "_entity" in key},
                "fc_entity": "input_number.fc",
            },
        )
        assert result["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
    assert coordinator.call_count == 1

    assert entry.options[CONF_LIVE_READINGS] == ["ph_entity"]
    assert states(hass, [CHLORINE]) == {STATE_UNAVAILABLE}
    assert status(hass) == "test_too_old"


async def test_options_set_and_clear_the_test_time(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """The test time can be chosen and removed again, and targets are kept."""
    set_test_age(hass, timedelta(0))
    entry = await setup_pool(
        hass, mock_config_entry_data_saltwater, **{CONF_TARGET_PH: 7.6}
    )
    flow = hass.config_entries.options

    async def save(user_input: dict[str, Any]) -> None:
        """Go through all steps of the options dialog."""
        result = await flow.async_init(entry.entry_id)
        result = await flow.async_configure(result["flow_id"], user_input={})
        result = await flow.async_configure(result["flow_id"], user_input={})
        assert result["step_id"] == "water_test"
        result = await flow.async_configure(result["flow_id"], user_input=user_input)
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()

    await save(
        {
            CONF_TEST_TIME_ENTITY: TEST_TIME,
            CONF_MAX_TEST_AGE_DAYS: 7,
            CONF_LIVE_READINGS: ["ph_entity"],
        }
    )
    assert entry.options[CONF_TEST_TIME_ENTITY] == TEST_TIME
    assert entry.options[CONF_MAX_TEST_AGE_DAYS] == 7
    assert entry.options[CONF_LIVE_READINGS] == ["ph_entity"]
    assert status(hass) == "ok"

    # Only mapped readings can be live, so one that is mapped later is checked
    with pytest.raises(InvalidData):
        await save({CONF_LIVE_READINGS: ["tds_entity"]})

    await save({})
    assert entry.options[CONF_TEST_TIME_ENTITY] is None
    assert entry.options[CONF_MAX_TEST_AGE_DAYS] == 7
    assert entry.options[CONF_TARGET_PH] == 7.6
    assert status(hass) == "test_age_unknown"
