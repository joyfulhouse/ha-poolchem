"""Tests for Pool Chemistry coordinator."""

from __future__ import annotations

from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfTemperature
from homeassistant.core import HomeAssistant
from pypoolchem import calculate_csi
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.poolchem.const import (
    CONF_BORATES_ENTITY,
    CONF_ENABLE_DOSE_BORATES,
    CONF_ENABLE_DOSE_SALT,
    CONF_TARGET_BORATES,
    DOMAIN,
    WaterBalanceState,
)
from custom_components.poolchem.coordinator import PoolChemCoordinator


async def async_setup_coordinator(
    hass: HomeAssistant, entry: MockConfigEntry
) -> PoolChemCoordinator:
    """Set up the config entry through Home Assistant and return its coordinator.

    ``async_config_entry_first_refresh`` may only run while the entry is in
    ``SETUP_IN_PROGRESS``, so the coordinator has to be created by the real
    ``async_setup_entry`` path rather than instantiated directly.
    """
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator: PoolChemCoordinator = entry.runtime_data
    return coordinator


async def test_coordinator_calculates_csi(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test coordinator calculates CSI correctly."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    assert coordinator.data is not None
    assert coordinator.data.csi is not None
    # With pH=7.5, temp=84, TA=80, CH=300, CYA=40, CSI should be slightly negative
    assert -1.0 < coordinator.data.csi < 1.0
    assert coordinator.data.balance_state in [
        WaterBalanceState.BALANCED,
        WaterBalanceState.SLIGHTLY_CORROSIVE,
        WaterBalanceState.SLIGHTLY_SCALING,
    ]


async def test_coordinator_calculates_lsi(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test coordinator calculates LSI correctly."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    assert coordinator.data is not None
    assert coordinator.data.lsi is not None
    # 7.5 + TF 0.7 + CF (log10(300) - 0.4) + AF log10(CYA-corrected TA)
    # - 12.37 for 3200 ppm salt
    assert coordinator.data.lsi == pytest.approx(-0.27, abs=0.02)


@pytest.mark.parametrize(
    ("tds", "lsi"),
    [
        (None, -0.27),  # No TDS sensor: the salt reading, 3200 ppm
        ("500", -0.27),  # The salt reading is higher: 3200 ppm
        ("5000", -0.33),
        # An assumed TDS would give a wrong LSI
        ("unavailable", None),
        ("0", None),
        ("-5", None),
        ("40001", None),
    ],
)
async def test_only_lsi_needs_tds(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
    tds: str | None,
    lsi: float | None,
) -> None:
    """LSI follows the TDS sensor. Without a reading, only LSI is unavailable."""
    if tds is None:
        del mock_config_entry_data["tds_entity"]
    else:
        hass.states.async_set("sensor.pool_tds", tds)
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)

    data = (await async_setup_coordinator(hass, entry)).data

    assert data.lsi == (None if lsi is None else pytest.approx(lsi, abs=0.02))
    assert (data.target_lsi is None) == (lsi is None)
    assert data.csi is not None
    assert data.target_csi is not None
    assert data.dose_acid is not None
    assert data.unused_readings == ([] if lsi is not None else ["TDS"])


async def test_lsi_without_tds_and_salt_sensor(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Without both sensors, TDS counts as 1000 ppm."""
    del mock_config_entry_data["tds_entity"]
    del mock_config_entry_data["salt_entity"]
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)

    data = (await async_setup_coordinator(hass, entry)).data

    assert data.lsi == pytest.approx(-0.1, abs=0.02)


async def test_coordinator_calculates_fc_cya_ratio(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test coordinator calculates FC/CYA ratio correctly."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    assert coordinator.data is not None
    # FC=5, CYA=40 -> ratio = 5/40 * 100 = 12.5%
    assert coordinator.data.fc_cya_ratio == pytest.approx(12.5, rel=0.01)
    assert coordinator.data.fc_is_adequate is True  # 12.5% > 7.5% minimum


async def test_coordinator_handles_celsius_temperature(
    hass: HomeAssistant,
    mock_source_entities_celsius: None,
    mock_config_entry_data_minimal: dict[str, Any],
) -> None:
    """Test coordinator converts Celsius to Fahrenheit correctly."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data_minimal,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    assert coordinator.data is not None
    assert coordinator.data.water is not None
    # 28.89°C should convert to approximately 84°F
    assert coordinator.data.water.temperature_f == pytest.approx(84.0, rel=0.1)


async def test_coordinator_handles_unavailable_sensor(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test coordinator handles unavailable sensors gracefully."""
    # Make pH sensor unavailable
    hass.states.async_set("sensor.pool_ph", STATE_UNAVAILABLE)

    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    # CSI/LSI should not be calculable without pH
    assert coordinator.data is not None
    assert coordinator.data.csi is None
    assert coordinator.data.lsi is None
    assert coordinator.data.balance_state == WaterBalanceState.UNKNOWN
    assert coordinator.data.errors is not None
    assert "pH" in coordinator.data.errors[0]


async def test_coordinator_calculates_doses(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test coordinator calculates dosing recommendations."""
    # Set pH slightly high to need acid
    hass.states.async_set("sensor.pool_ph", "7.8")
    # Set FC low to need chlorine
    hass.states.async_set("sensor.pool_fc", "2.0")

    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    assert coordinator.data is not None

    # Should have acid dose recommendation (pH 7.8 -> 7.5)
    assert coordinator.data.dose_acid is not None
    assert coordinator.data.dose_acid.amount > 0

    # Should have chlorine dose recommendation (FC 2 -> 5)
    assert coordinator.data.dose_chlorine is not None
    # 3 ppm in 15,000 gal is 170 g of chlorine: 46 fl oz at 125 g/L
    assert coordinator.data.dose_chlorine.amount == pytest.approx(46, rel=0.02)


async def test_coordinator_updates_on_state_change(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Test coordinator updates when source entities change."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    initial_csi = coordinator.data.csi

    # Change pH
    hass.states.async_set("sensor.pool_ph", "7.8")
    await hass.async_block_till_done()

    # Trigger refresh (simulating state change event)
    await coordinator.async_request_refresh()

    # CSI should have changed
    assert coordinator.data.csi != initial_csi


async def test_coordinator_minimal_config(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_minimal: dict[str, Any],
) -> None:
    """Test coordinator works with minimal configuration."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data_minimal,
        options={},
    )
    entry.add_to_hass(hass)

    coordinator = await async_setup_coordinator(hass, entry)

    assert coordinator.data is not None
    # CSI/LSI should still work with defaults for optional sensors
    assert coordinator.data.csi is not None
    assert coordinator.data.lsi is not None
    # Without a borates sensor the pool is assumed to have none
    assert coordinator.data.dose_acid is not None


@pytest.mark.parametrize("salt_state", [STATE_UNAVAILABLE, "0.0"])
@pytest.mark.parametrize("cya_state", [STATE_UNAVAILABLE, "nan", "-1"])
async def test_no_dose_without_a_reading(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
    cya_state: str,
    salt_state: str,
) -> None:
    """A missing reading must not be dosed as if the water contained 0 ppm."""
    hass.states.async_set("sensor.pool_cya", cya_state)
    hass.states.async_set("sensor.pool_salt", salt_state)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data_saltwater,  # has no borates sensor
        options={CONF_ENABLE_DOSE_SALT: True, CONF_ENABLE_DOSE_BORATES: True},
    )
    entry.add_to_hass(hass)

    data = (await async_setup_coordinator(hass, entry)).data

    assert data.dose_cya is None
    assert data.dose_salt is None
    assert data.dose_borates is None
    assert data.fc_is_adequate is None
    # A mapped sensor without a reading must not be replaced by a default
    assert data.csi is None
    assert data.balance_state is WaterBalanceState.UNKNOWN


async def test_measured_zero_is_dosed(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """A real 0 ppm reading still produces a dose."""
    hass.states.async_set("sensor.pool_cya", "0")
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)

    data = (await async_setup_coordinator(hass, entry)).data

    # 40 ppm in 15,000 US gal is 2271 g of cyanuric acid, or 80.1 oz
    assert data.dose_cya is not None
    assert data.dose_cya.amount == pytest.approx(80.1, rel=0.01)


async def test_acid_dose_size_and_direction(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
) -> None:
    """Acid doses are the right size, and never given when pH is already low."""
    hass.states.async_set("sensor.pool_ph", "7.8")
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)
    coordinator = await async_setup_coordinator(hass, entry)

    # Closed-system carbonate chemistry for pH 7.8 -> 7.5 at TA 80 in 15,000 gal
    # needs about 10.6 fl oz of 31.45% acid at CYA 0, and 13.9 at CYA 40.
    assert coordinator.data.dose_acid is not None
    assert 10.6 < coordinator.data.dose_acid.amount < 13.9

    hass.states.async_set("sensor.pool_ph", "7.2")
    await coordinator.async_refresh()
    assert coordinator.data.dose_acid is not None
    assert coordinator.data.dose_acid.amount == 0


@pytest.mark.parametrize(
    ("entity_id", "value", "has_dose"),
    [
        ("sensor.pool_ph", "9", True),
        ("sensor.pool_ph", "9.1", False),
        ("sensor.pool_ph", "14", False),
        ("sensor.pool_ph", "78", False),
        ("sensor.pool_ph", "0", False),
        ("sensor.pool_ta", "500", True),
        ("sensor.pool_ta", "8000", False),
        ("sensor.pool_ta", "nan", False),
        ("sensor.pool_borates", "50", True),
        ("sensor.pool_borates", "100", True),
        ("sensor.pool_borates", "121", False),
        ("sensor.pool_borates", "5000", False),
        ("sensor.pool_borates", STATE_UNAVAILABLE, False),
    ],
)
async def test_no_acid_dose_from_a_faulty_reading(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
    entity_id: str,
    value: str,
    has_dose: bool,
) -> None:
    """An implausible reading must not recommend gallons of acid."""
    hass.states.async_set("sensor.pool_ph", "7.8")
    hass.states.async_set(entity_id, value)
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)

    data = (await async_setup_coordinator(hass, entry)).data

    assert (data.dose_acid is not None) is has_dose


@pytest.mark.parametrize("ph", ["0", "5.9", "9.1", "14"])
async def test_no_water_balance_from_an_impossible_ph(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data: dict[str, Any],
    ph: str,
) -> None:
    """A pH probe that reads 0 must not show a CSI of about -7.5."""
    hass.states.async_set("sensor.pool_ph", ph)
    entry = MockConfigEntry(domain=DOMAIN, data=mock_config_entry_data, options={})
    entry.add_to_hass(hass)

    data = (await async_setup_coordinator(hass, entry)).data

    assert data.csi is None
    assert data.lsi is None
    assert data.balance_state is WaterBalanceState.UNKNOWN
    assert data.errors == ["No plausible reading for: pH"]


DOSES = {
    "sensor.pool_ph": "dose_acid",
    "sensor.pool_fc": "dose_chlorine",
    "sensor.pool_ta": "dose_alkalinity",
    "sensor.pool_ch": "dose_calcium",
    "sensor.pool_cya": "dose_cya",
    "sensor.pool_salt": "dose_salt",
    "sensor.pool_borates": "dose_borates",
}


@pytest.mark.parametrize(
    ("entity_id", "low", "high", "too_low", "too_high"),
    [
        ("sensor.pool_temp", "33", "120", "32", "121"),
        ("sensor.pool_ph", "6", "9", "0.0", "9.1"),
        ("sensor.pool_fc", "0", "80", "-0.1", "81"),
        ("sensor.pool_ta", "50", "500", "0", "501"),
        ("sensor.pool_ch", "1", "1600", "0", "1601"),
        ("sensor.pool_cya", "0", "150", "-1", "301"),
        ("sensor.pool_salt", "1", "40000", "0", "40001"),
        ("sensor.pool_borates", "0", "20", "-1", "121"),
    ],
)
async def test_implausible_readings_give_no_result(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_saltwater: dict[str, Any],
    entity_id: str,
    low: str,
    high: str,
    too_low: str,
    too_high: str,
) -> None:
    """Every input is checked, and plausible extremes still work."""
    unit = {"unit_of_measurement": UnitOfTemperature.FAHRENHEIT}
    attributes = unit if entity_id == "sensor.pool_temp" else {}
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            **mock_config_entry_data_saltwater,
            CONF_BORATES_ENTITY: "sensor.pool_borates",
        },
        options={CONF_ENABLE_DOSE_SALT: True, CONF_ENABLE_DOSE_BORATES: True},
    )
    entry.add_to_hass(hass)
    coordinator = await async_setup_coordinator(hass, entry)
    dose = DOSES.get(entity_id)

    for value in (low, high):
        hass.states.async_set(entity_id, value, attributes)
        await coordinator.async_refresh()
        assert coordinator.data.csi is not None, value
        if dose:
            assert getattr(coordinator.data, dose) is not None, value

    for value in (too_low, too_high, "nan", "inf", STATE_UNKNOWN, STATE_UNAVAILABLE):
        hass.states.async_set(entity_id, value, attributes)
        await coordinator.async_refresh()
        if entity_id != "sensor.pool_fc":  # The indices don't use FC
            assert coordinator.data.csi is None, value
            assert coordinator.data.lsi is None, value
            assert coordinator.data.balance_state is WaterBalanceState.UNKNOWN
        if dose:
            assert getattr(coordinator.data, dose) is None, value


async def test_acid_dose_never_assumes_borates(
    hass: HomeAssistant,
    mock_source_entities: None,
    mock_config_entry_data_minimal: dict[str, Any],
) -> None:
    """Without a borates sensor the acid dose is the one for water without borates."""
    hass.states.async_set("sensor.pool_ph", "7.8")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=mock_config_entry_data_minimal,
        options={CONF_TARGET_BORATES: 50},
    )
    entry.add_to_hass(hass)

    data = (await async_setup_coordinator(hass, entry)).data

    # 50 ppm of borates would need almost three times as much
    assert data.dose_acid is not None
    assert data.dose_acid.amount == pytest.approx(11.93, abs=0.01)
    # The target index doesn't assume borates either
    assert data.target_csi == pytest.approx(
        calculate_csi(
            ph=7.5,
            temperature_f=84,
            calcium_hardness=350,
            total_alkalinity=80,
            cyanuric_acid=40,
        )
    )
