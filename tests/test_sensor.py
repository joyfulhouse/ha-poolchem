"""Tests for Pool Chemistry sensors."""

from __future__ import annotations

from datetime import timedelta
import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.poolchem.const import (
    CONF_ACID_TYPE,
    CONF_CHLORINE_TYPE,
    CONF_POOL_TYPE,
    DOMAIN,
    SENSOR_CSI,
    SENSOR_FC_CYA_RATIO,
    SENSOR_LSI,
    SENSOR_WATER_BALANCE,
    PoolType,
    WaterBalanceState,
)

MANIFEST = json.loads(Path("custom_components/poolchem/manifest.json").read_text())


async def test_sensors_created(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test that sensors are created correctly."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Check CSI sensor exists
    csi_state = hass.states.get(f"sensor.test_pool_{SENSOR_CSI}")
    assert csi_state is not None
    assert csi_state.state != "unavailable"

    # Check LSI sensor exists
    lsi_state = hass.states.get(f"sensor.test_pool_{SENSOR_LSI}")
    assert lsi_state is not None
    assert lsi_state.state != "unavailable"
    # The salt reading is higher than the TDS reading, so LSI uses it
    assert lsi_state.attributes["tds"] == 3200

    # Check water balance sensor exists
    balance_state = hass.states.get(f"sensor.test_pool_{SENSOR_WATER_BALANCE}")
    assert balance_state is not None
    assert balance_state.state in [s.value for s in WaterBalanceState]

    # Check FC/CYA ratio sensor exists
    ratio_state = hass.states.get(f"sensor.test_pool_{SENSOR_FC_CYA_RATIO}")
    assert ratio_state is not None


async def test_csi_sensor_attributes(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test CSI sensor has expected attributes."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    csi_state = hass.states.get(f"sensor.test_pool_{SENSOR_CSI}")
    assert csi_state is not None

    attrs = csi_state.attributes
    assert "ph" in attrs
    assert attrs["ph"] == 7.5
    assert "temperature_f" in attrs
    assert attrs["temperature_f"] == 84
    assert "calcium_hardness" in attrs
    assert attrs["calcium_hardness"] == 300
    assert "total_alkalinity" in attrs
    assert attrs["total_alkalinity"] == 80


async def test_fc_cya_ratio_attributes(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test FC/CYA ratio sensor has expected attributes."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    ratio_state = hass.states.get(f"sensor.test_pool_{SENSOR_FC_CYA_RATIO}")
    assert ratio_state is not None

    attrs = ratio_state.attributes
    assert "free_chlorine" in attrs
    assert attrs["free_chlorine"] == 5.0
    assert "cyanuric_acid" in attrs
    assert attrs["cyanuric_acid"] == 40
    assert "is_adequate" in attrs
    assert attrs["is_adequate"] is True


async def test_dosing_sensors_created(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test that dosing sensors are created when enabled."""
    # Set pH high to trigger acid dose
    hass.states.async_set("sensor.pool_ph", "7.8")

    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},  # Use defaults (all dosing enabled)
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Check acid dose sensor exists (entity ID derived from translation name)
    acid_state = hass.states.get("sensor.test_pool_acid_dose")
    assert acid_state is not None

    # Check chlorine dose sensor exists
    chlorine_state = hass.states.get("sensor.test_pool_chlorine_dose")
    assert chlorine_state is not None

    # Check alkalinity dose sensor exists
    alk_state = hass.states.get("sensor.test_pool_baking_soda_dose")
    assert alk_state is not None


async def test_dosing_sensor_attributes(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test dosing sensors have expected attributes."""
    # Set pH high to trigger acid dose
    hass.states.async_set("sensor.pool_ph", "7.8")

    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    acid_state = hass.states.get("sensor.test_pool_acid_dose")
    assert acid_state is not None

    attrs = acid_state.attributes
    assert "chemical" in attrs
    assert "unit" in attrs


async def test_sensor_device_info(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test sensors have correct device info."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_reg = er.async_get(hass)
    entity = entity_reg.async_get(f"sensor.test_pool_{SENSOR_CSI}")

    assert entity is not None
    assert entity.unique_id == f"{entry.entry_id}_{SENSOR_CSI}"

    device = dr.async_get(hass).async_get_device({(DOMAIN, entry.entry_id)})
    assert device is not None
    assert device.sw_version == MANIFEST["version"]


@pytest.mark.parametrize(
    ("acid", "chlorine", "unit"),
    [
        ("muriatic_31_45", "bleach_12_5", "fl oz"),
        ("dry_acid", "cal_hypo_65", "oz"),
        ("dry_acid", "trichlor", "oz"),
    ],
)
async def test_dose_unit_matches_chemical(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
    acid: str,
    chlorine: str,
    unit: str,
) -> None:
    """Liquids are dosed in fluid ounces and solids in ounces by weight."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={CONF_ACID_TYPE: acid, CONF_CHLORINE_TYPE: chlorine},
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    for entity_id in ("sensor.test_pool_acid_dose", "sensor.test_pool_chlorine_dose"):
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.attributes["unit_of_measurement"] == unit


async def test_saltwater_pool_has_salt_sensor(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
) -> None:
    """Test saltwater pools have salt dosing sensor."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data_saltwater,
        options={"enable_dose_salt": True},
    )
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Salt dose sensor should exist for saltwater pools
    salt_state = hass.states.get("sensor.salt_pool_salt_dose")
    assert salt_state is not None


async def test_ph_drops_to_zero_and_comes_back(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """A pH probe that reads 0 while the pump is off gives no dose and no index."""
    hass.states.async_set("sensor.pool_ph", "7.8")
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_ids = [
        f"sensor.test_pool_{key}"
        for key in ("acid_dose", "csi", "lsi", "target_csi", "target_lsi")
    ]
    now = dt_util.utcnow()

    async def states_at_ph(ph: str) -> list[str]:
        """Change pH and let the coordinator's refresh cooldown pass."""
        nonlocal now
        hass.states.async_set("sensor.pool_ph", ph)
        await hass.async_block_till_done()
        now += timedelta(seconds=30)
        async_fire_time_changed(hass, now)
        await hass.async_block_till_done()
        states = [hass.states.get(entity_id) for entity_id in entity_ids]
        return [state.state for state in states if state is not None]

    before = await states_at_ph("7.8")
    assert len(before) == len(entity_ids)
    assert "unavailable" not in before

    assert await states_at_ph("0.0") == ["unavailable"] * len(entity_ids)
    balance = hass.states.get("sensor.test_pool_water_balance")
    assert balance is not None
    assert balance.state == "unknown"

    assert await states_at_ph("7.8") == before
    balance = hass.states.get("sensor.test_pool_water_balance")
    assert balance is not None
    assert balance.state != "unknown"


@pytest.mark.parametrize(
    ("cya", "not_calculated", "balance"),
    [
        ("155", ["LSI"], "severely_corrosive"),
        ("170", ["CSI", "LSI"], "unknown"),
    ],
)
async def test_too_little_alkalinity_is_explained(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
    cya: str,
    not_calculated: list[str],
    balance: str,
) -> None:
    """CYA can make up all of the alkalinity. Only the affected indices are missing."""
    hass.states.async_set("sensor.pool_ta", "50")
    hass.states.async_set("sensor.pool_cya", cya)
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    states = {
        key: hass.states.get(f"sensor.test_pool_{key}")
        for key in (
            "csi",
            "lsi",
            "water_balance",
            "target_csi",
            "target_lsi",
            "baking_soda_dose",
            "acid_dose",
            "reading_status",
        )
    }
    values = {key: state.state for key, state in states.items() if state is not None}
    assert (values["csi"] == "unavailable") == ("CSI" in not_calculated)
    assert values["lsi"] == "unavailable"
    assert values["water_balance"] == balance
    for key in ("target_csi", "target_lsi"):
        assert values[key] != "unavailable"
    # LSI alone doesn't prove that a reading is wrong, so the doses stay
    contradicting = "CSI" in not_calculated
    for key in ("baking_soda_dose", "acid_dose"):
        assert (values[key] == "unavailable") == contradicting

    # No test time is set up here, but this explains the missing values
    assert values["reading_status"] == "alkalinity_too_low"
    status = states["reading_status"]
    assert status is not None
    assert status.attributes["not_calculated"] == not_calculated
    assert status.attributes["check_readings"] == (
        ["pH", "TA", "CYA"] if contradicting else []
    )


DOSES = ["acid", "baking_soda", "stabilizer", "borates", "chlorine", "calcium", "salt"]


@pytest.mark.parametrize(
    ("changed", "check", "hidden"),
    [
        # Borates sensor reads 100 in a pool without borates: 12 times too much acid
        ({}, ["pH", "TA", "borates"], ["acid", "baking_soda", "borates"]),
        ({"borates": "0"}, [], []),
        ({"cya": "30"}, ["pH", "TA", "CYA", "borates"], DOSES[:4]),
        ({"borates": "0", "cya": "170"}, ["pH", "TA", "CYA"], DOSES[:3]),
        # No index is calculated here, but the readings still contradict each other
        (
            {"ch": "unavailable"},
            ["pH", "TA", "borates"],
            [*DOSES[:2], "borates", "calcium"],
        ),
        ({"ph": "0", "cya": "170"}, ["TA", "CYA", "borates"], DOSES[:4]),
        # Acidic water with a lot of CYA is real, and needs the baking soda. LSI fails.
        ({"ph": "6.5", "ta": "20", "cya": "100", "borates": "0"}, [], []),
        # Without a pH reading, the others fit together at a usual pH
        ({"ph": "0"}, [], ["acid"]),
    ],
)
async def test_no_dose_from_contradicting_readings(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
    changed: dict[str, str],
    check: list[str],
    hidden: list[str],
) -> None:
    """A dose is hidden if it uses a reading that can't be right with the others."""
    readings = {"ph": "8.2", "ta": "50", "cya": "0", "borates": "100", **changed}
    for key, value in readings.items():
        hass.states.async_set(f"sensor.pool_{key}", value)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={**mock_config_entry_data, CONF_POOL_TYPE: PoolType.SALTWATER},
        options={
            "target_ph": 7.5,
            "enable_dose_salt": True,
            "enable_dose_borates": True,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    doses = {key: hass.states.get(f"sensor.test_pool_{key}_dose") for key in DOSES}
    values = {key: state.state for key, state in doses.items() if state is not None}
    assert len(values) == len(DOSES)
    unavailable = {key for key, value in values.items() if value == "unavailable"}
    assert unavailable == set(hidden)
    if changed == {"borates": "0"}:
        assert float(values["acid"]) == pytest.approx(14, abs=0.5)

    status = hass.states.get("sensor.test_pool_reading_status")
    assert status is not None
    lsi_fails = "LSI" in status.attributes["not_calculated"]
    assert (status.state == "alkalinity_too_low") == (bool(check) or lsi_fails)
    assert status.attributes["check_readings"] == check
