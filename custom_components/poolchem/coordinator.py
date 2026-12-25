"""DataUpdateCoordinator for Pool Chemistry integration.

This coordinator is event-driven - it recalculates chemistry when source
sensor entities change, rather than polling on a fixed interval.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfTemperature,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import (
    EventStateChangedData,
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from pypoolchem import (
    CalculationError,
    ChemicalType,
    WaterChemistry,
    calculate_alkalinity_dose,
    calculate_borate_dose,
    calculate_calcium_dose,
    calculate_chlorine_dose,
    calculate_csi,
    calculate_cya_dose,
    calculate_lsi,
    calculate_ph_dose,
    calculate_salt_dose,
)
from pypoolchem.dosing.calculator import DosingResult
from pypoolchem.dosing.chemicals import get_chemical

from .const import (
    ACID_DRY_ACID,
    ACID_MURIATIC_14_5,
    ACID_MURIATIC_28_3,
    ACID_MURIATIC_31_45,
    ACID_MURIATIC_34_6,
    ALL_ENTITY_KEYS,
    CHLORINE_BLEACH_6,
    CHLORINE_BLEACH_8_25,
    CHLORINE_BLEACH_10,
    CHLORINE_BLEACH_12_5,
    CHLORINE_CAL_HYPO_65,
    CHLORINE_CAL_HYPO_73,
    CHLORINE_DICHLOR,
    CHLORINE_TRICHLOR,
    CONF_ACID_TYPE,
    CONF_BORATES_ENTITY,
    CONF_CH_ENTITY,
    CONF_CHLORINE_TYPE,
    CONF_CYA_ENTITY,
    CONF_ENABLE_DOSE_ACID,
    CONF_ENABLE_DOSE_ALKALINITY,
    CONF_ENABLE_DOSE_BORATES,
    CONF_ENABLE_DOSE_CALCIUM,
    CONF_ENABLE_DOSE_CHLORINE,
    CONF_ENABLE_DOSE_CYA,
    CONF_ENABLE_DOSE_SALT,
    CONF_FC_ENTITY,
    CONF_LIVE_READINGS,
    CONF_MAX_TEST_AGE_DAYS,
    CONF_PH_ENTITY,
    CONF_POOL_NAME,
    CONF_POOL_TYPE,
    CONF_SALT_ENTITY,
    CONF_TA_ENTITY,
    CONF_TARGET_BORATES,
    CONF_TARGET_CH,
    CONF_TARGET_CYA,
    CONF_TARGET_FC,
    CONF_TARGET_PH,
    CONF_TARGET_SALT,
    CONF_TARGET_TA,
    CONF_TDS_ENTITY,
    CONF_TEMP_ENTITY,
    CONF_TEST_TIME_ENTITY,
    CONF_VOLUME_GALLONS,
    CSI_BALANCED_HIGH,
    CSI_BALANCED_LOW,
    CSI_SEVERELY_CORROSIVE,
    CSI_SLIGHTLY_SCALING,
    DEFAULT_ACID_TYPE,
    DEFAULT_BORATES,
    DEFAULT_CHLORINE_TYPE,
    DEFAULT_CYA,
    DEFAULT_ENABLE_DOSE_ACID,
    DEFAULT_ENABLE_DOSE_ALKALINITY,
    DEFAULT_ENABLE_DOSE_BORATES,
    DEFAULT_ENABLE_DOSE_CALCIUM,
    DEFAULT_ENABLE_DOSE_CHLORINE,
    DEFAULT_ENABLE_DOSE_CYA,
    DEFAULT_ENABLE_DOSE_SALT,
    DEFAULT_MAX_TEST_AGE_DAYS,
    DEFAULT_SALT,
    DEFAULT_TARGET_BORATES,
    DEFAULT_TARGET_CH,
    DEFAULT_TARGET_CYA,
    DEFAULT_TARGET_FC,
    DEFAULT_TARGET_PH,
    DEFAULT_TARGET_SALT,
    DEFAULT_TARGET_TA,
    DEFAULT_TDS,
    DOMAIN,
    PLAUSIBLE_RANGES,
    READING_NAMES,
    REQUIRED_ENTITIES,
    TEST_READINGS,
    TEST_TIME_TOLERANCE,
    PoolType,
    ReadingStatus,
    WaterBalanceState,
)

_LOGGER = logging.getLogger(__name__)

# Mapping from const acid types to pypoolchem ChemicalType
ACID_TYPE_MAP: dict[str, ChemicalType] = {
    ACID_MURIATIC_14_5: ChemicalType.MURIATIC_ACID_14_5,
    ACID_MURIATIC_28_3: ChemicalType.MURIATIC_ACID_28_3,
    ACID_MURIATIC_31_45: ChemicalType.MURIATIC_ACID_31_45,
    ACID_MURIATIC_34_6: ChemicalType.MURIATIC_ACID_34_6,
    ACID_DRY_ACID: ChemicalType.DRY_ACID,
}

# Mapping from const chlorine types to pypoolchem ChemicalType
CHLORINE_TYPE_MAP: dict[str, ChemicalType] = {
    CHLORINE_BLEACH_6: ChemicalType.BLEACH_6,
    CHLORINE_BLEACH_8_25: ChemicalType.BLEACH_8_25,
    CHLORINE_BLEACH_10: ChemicalType.BLEACH_10,
    CHLORINE_BLEACH_12_5: ChemicalType.BLEACH_12_5,
    CHLORINE_CAL_HYPO_65: ChemicalType.CAL_HYPO_65,
    CHLORINE_CAL_HYPO_73: ChemicalType.CAL_HYPO_73,
    CHLORINE_DICHLOR: ChemicalType.DICHLOR,
    CHLORINE_TRICHLOR: ChemicalType.TRICHLOR,
}


@dataclass
class PoolChemData:
    """Container for calculated pool chemistry data."""

    # Water chemistry snapshot
    water: WaterChemistry | None = None

    # Water balance indices
    csi: float | None = None
    lsi: float | None = None
    balance_state: WaterBalanceState = WaterBalanceState.UNKNOWN

    # Target water balance indices (what CSI/LSI would be if targets achieved)
    target_csi: float | None = None
    target_lsi: float | None = None
    target_balance_state: WaterBalanceState = WaterBalanceState.UNKNOWN

    # FC/CYA relationship
    fc_cya_ratio: float | None = None
    fc_is_adequate: bool | None = None

    # Dosing recommendations
    dose_acid: DosingResult | None = None
    dose_chlorine: DosingResult | None = None
    dose_alkalinity: DosingResult | None = None
    dose_calcium: DosingResult | None = None
    dose_cya: DosingResult | None = None
    dose_salt: DosingResult | None = None
    dose_borates: DosingResult | None = None

    # Whether the readings can be used
    reading_status: ReadingStatus = ReadingStatus.OK
    unused_readings: list[str] = field(default_factory=list)
    not_calculated: list[str] = field(default_factory=list)
    check_readings: list[str] = field(default_factory=list)
    last_tested: datetime | None = None
    test_valid_until: datetime | None = None

    # Metadata
    last_updated: datetime | None = None
    errors: list[str] | None = None


def contradicting_readings(
    ph: float | None, ta: float | None, cya: float | None, borates: float | None
) -> list[str]:
    """Return the readings that can't all be right, or an empty list.

    CYA and borates are part of total alkalinity. How much they add depends on pH. If
    they leave no carbonate alkalinity, at least one of these readings is wrong.
    pypoolchem refuses to calculate CSI then, whatever the other readings are.
    LSI is no proof: its CYA table stops at pH 7, so it also fails for real water.
    """
    if ta is None:
        return []
    try:
        calculate_csi(
            # Without a pH reading, see if the others fit together at a usual pH
            ph=DEFAULT_TARGET_PH if ph is None else ph,
            total_alkalinity=ta,
            cyanuric_acid=cya or 0,
            borates=borates or 0,
            # Any value: these don't affect the alkalinity
            temperature_f=80,
            calcium_hardness=300,
        )
    except CalculationError:
        involved = {
            CONF_PH_ENTITY: ph is not None,
            CONF_TA_ENTITY: True,
            CONF_CYA_ENTITY: bool(cya),
            CONF_BORATES_ENTITY: bool(borates),
        }
        return [key for key, is_involved in involved.items() if is_involved]
    return []


class PoolChemCoordinator(DataUpdateCoordinator[PoolChemData]):
    """Coordinator for pool chemistry calculations.

    This coordinator listens to state changes from source sensor entities
    and recalculates chemistry values when they change.
    """

    config_entry: ConfigEntry
    _unsubscribe: Callable[[], None] | None = None
    _cancel_test_timer: Callable[[], None] | None = None

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator.

        Args:
            hass: Home Assistant instance.
            entry: Config entry for this integration instance.
        """
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=None,  # Event-driven only
        )
        self.config_entry = entry
        self._entity_map: dict[str, str | None] = self._build_entity_map()
        self._ignored_keys: frozenset[str] = frozenset()
        # By entry, and not in the coordinator: every settings change creates a new one
        self._wrong_test_times: dict[str, datetime] = hass.data.setdefault(DOMAIN, {})

    def _build_entity_map(self) -> dict[str, str | None]:
        """Build mapping of config keys to entity IDs."""
        data = self.config_entry.data
        return {key: data.get(key) for key in ALL_ENTITY_KEYS}

    @property
    def pool_name(self) -> str:
        """Return the pool name."""
        return str(self.config_entry.data.get(CONF_POOL_NAME, "Pool"))

    @property
    def pool_volume(self) -> int:
        """Return the pool volume in gallons."""
        return int(self.config_entry.data.get(CONF_VOLUME_GALLONS, 15000))

    @property
    def pool_type(self) -> PoolType:
        """Return the pool type."""
        return PoolType(self.config_entry.data.get(CONF_POOL_TYPE, PoolType.CHLORINE))

    @property
    def is_saltwater(self) -> bool:
        """Return True if this is a saltwater pool."""
        return self.pool_type == PoolType.SALTWATER

    def _get_option(self, key: str, default: Any) -> Any:
        """Get option value from options, falling back to default.

        Options contain targets, chemical types, and dosing toggles.
        These are set during initial config flow and editable via options flow.
        """
        return self.config_entry.options.get(key, default)

    def _get_target(self, key: str, default: float) -> float:
        """Get target value from options."""
        return float(self._get_option(key, default))

    @property
    def target_ph(self) -> float:
        """Return target pH."""
        return self._get_target(CONF_TARGET_PH, DEFAULT_TARGET_PH)

    @property
    def target_fc(self) -> float:
        """Return target free chlorine."""
        return self._get_target(CONF_TARGET_FC, DEFAULT_TARGET_FC)

    @property
    def target_ta(self) -> float:
        """Return target total alkalinity."""
        return self._get_target(CONF_TARGET_TA, DEFAULT_TARGET_TA)

    @property
    def target_ch(self) -> float:
        """Return target calcium hardness."""
        return self._get_target(CONF_TARGET_CH, DEFAULT_TARGET_CH)

    @property
    def target_cya(self) -> float:
        """Return target cyanuric acid."""
        return self._get_target(CONF_TARGET_CYA, DEFAULT_TARGET_CYA)

    @property
    def target_salt(self) -> float:
        """Return target salt level."""
        return self._get_target(CONF_TARGET_SALT, DEFAULT_TARGET_SALT)

    @property
    def target_borates(self) -> float:
        """Return target borates level."""
        return self._get_target(CONF_TARGET_BORATES, DEFAULT_TARGET_BORATES)

    @property
    def acid_unit(self) -> str:
        """Return the pypoolchem unit of the configured acid."""
        return get_chemical(self._get_acid_chemical_type()).unit

    @property
    def chlorine_unit(self) -> str:
        """Return the pypoolchem unit of the configured chlorine."""
        return get_chemical(self._get_chlorine_chemical_type()).unit

    @property
    def test_time_entity(self) -> str | None:
        """Return the entity that holds the time of the last water test."""
        return self._get_option(CONF_TEST_TIME_ENTITY, None) or None

    @property
    def max_test_age(self) -> timedelta:
        """Return how old a water test may be."""
        days = self._get_option(CONF_MAX_TEST_AGE_DAYS, DEFAULT_MAX_TEST_AGE_DAYS)
        return timedelta(days=int(days))

    @property
    def test_reading_keys(self) -> frozenset[str]:
        """Return the mapped readings that come from a water test."""
        live = self._get_option(CONF_LIVE_READINGS, [])
        return frozenset(
            key
            for key in TEST_READINGS
            if self._entity_map.get(key) and key not in live
        )

    @property
    def needs_test_time(self) -> bool:
        """Return True if old test results can't be recognized."""
        return bool(self.test_reading_keys) and self.test_time_entity is None

    def _get_acid_chemical_type(self) -> ChemicalType:
        """Get the configured acid chemical type."""
        acid_type = self._get_option(CONF_ACID_TYPE, DEFAULT_ACID_TYPE)
        return ACID_TYPE_MAP.get(acid_type, ChemicalType.MURIATIC_ACID_31_45)

    def _get_chlorine_chemical_type(self) -> ChemicalType:
        """Get the configured chlorine chemical type."""
        chlorine_type = self._get_option(CONF_CHLORINE_TYPE, DEFAULT_CHLORINE_TYPE)
        return CHLORINE_TYPE_MAP.get(chlorine_type, ChemicalType.BLEACH_12_5)

    def _is_dose_enabled(self, key: str, default: bool) -> bool:
        """Check if a dosing sensor is enabled."""
        return bool(self._get_option(key, default))

    async def async_setup(self) -> None:
        """Set up event listeners for source entities."""
        entity_ids = [eid for eid in self._entity_map.values() if eid is not None]

        if not entity_ids:
            _LOGGER.warning("No source entities configured")
            return

        if self.test_time_entity:
            entity_ids.append(self.test_time_entity)

        # Register state change listener and store unsubscribe callback
        self._unsubscribe = async_track_state_change_event(
            self.hass,
            entity_ids,
            self._handle_state_change,
        )

        # Initial data fetch
        await self.async_config_entry_first_refresh()

    async def async_shutdown(self) -> None:
        """Shutdown the coordinator and clean up listeners."""
        if hasattr(self, "_unsubscribe") and self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None
        self._plan_test_check(None)
        await super().async_shutdown()

    @callback
    def _handle_state_change(self, event: Event[EventStateChangedData]) -> None:
        """Handle source entity state change."""
        entity_id = event.data["entity_id"]
        new_state = event.data["new_state"]

        _LOGGER.debug(
            "Source entity changed: %s -> %s",
            entity_id,
            new_state.state if new_state else "None",
        )

        self.hass.async_create_task(self.async_request_refresh())

    @callback
    def _plan_test_check(self, when: datetime | None) -> None:
        """Recalculate at a given time, because a test gets old without any event."""
        if self._cancel_test_timer:
            self._cancel_test_timer()
            self._cancel_test_timer = None
        if when is None:
            return

        @callback
        def _refresh(_now: datetime) -> None:
            self._cancel_test_timer = None
            self.hass.async_create_task(self.async_request_refresh())

        self._cancel_test_timer = async_track_point_in_utc_time(
            self.hass, _refresh, when
        )

    def _get_test_time(self) -> datetime | None:
        """Return when the water was tested, from a timestamp or input_datetime."""
        state = self.hass.states.get(self.test_time_entity or "")
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None
        try:
            tested = dt_util.parse_datetime(state.state)
            # Without a time zone, this is the time zone of Home Assistant
            return dt_util.as_utc(tested) if tested else None
        except (ValueError, OverflowError):
            return None

    def _check_water_test(self, data: PoolChemData, now: datetime) -> ReadingStatus:
        """Check the age of the water test and plan the next check."""
        self._plan_test_check(None)
        if not self.test_reading_keys:
            return ReadingStatus.OK
        if self.test_time_entity is None:
            return ReadingStatus.TEST_AGE_UNKNOWN

        data.last_tested = tested = self._get_test_time()
        if tested is None:
            return ReadingStatus.TEST_TIME_INVALID
        # A time in the future is wrong, and stays wrong when that moment has come
        if tested > now + TEST_TIME_TOLERANCE:
            self._wrong_test_times[self.config_entry.entry_id] = tested
        if tested == self._wrong_test_times.get(self.config_entry.entry_id):
            return ReadingStatus.TEST_TIME_INVALID

        data.test_valid_until = tested + self.max_test_age
        if now >= data.test_valid_until:
            return ReadingStatus.TEST_TOO_OLD
        self._plan_test_check(data.test_valid_until)
        return ReadingStatus.OK

    async def _async_update_data(self) -> PoolChemData:
        """Calculate pool chemistry from current entity states."""
        errors: list[str] = []
        now = dt_util.utcnow()
        data = PoolChemData(last_updated=now)

        # Don't use any reading from a test that is too old or has no valid time
        test_status = self._check_water_test(data, now)
        if test_status is ReadingStatus.TEST_TOO_OLD:
            errors.append(f"Water test is older than {self.max_test_age.days} days")
        elif test_status is ReadingStatus.TEST_TIME_INVALID:
            errors.append("Time of the water test is missing or in the future")
        test_rejected = bool(errors)
        self._ignored_keys = self.test_reading_keys if test_rejected else frozenset()

        # Get required values
        temp_f = self._get_temperature()
        ph = self._get_numeric(CONF_PH_ENTITY)
        fc = self._get_numeric(CONF_FC_ENTITY)
        ta = self._get_numeric(CONF_TA_ENTITY)
        ch = self._get_numeric(CONF_CH_ENTITY)

        # Doses need the actual reading: assuming 0 ppm would recommend a full dose.
        # Balance calculations use a default only when no sensor is mapped.
        cya_reading = self._get_numeric(CONF_CYA_ENTITY)
        salt_reading = self._get_numeric(CONF_SALT_ENTITY)
        borates_reading = self._get_numeric(CONF_BORATES_ENTITY)
        cya = cya_reading or DEFAULT_CYA
        salt = salt_reading or DEFAULT_SALT
        tds_reading = self._get_numeric(CONF_TDS_ENTITY)
        tds = tds_reading or DEFAULT_TDS
        borates = borates_reading or DEFAULT_BORATES

        # Check if we have enough data for water balance calculations
        readings = {
            CONF_TEMP_ENTITY: temp_f,
            CONF_PH_ENTITY: ph,
            CONF_FC_ENTITY: fc,
            CONF_TA_ENTITY: ta,
            CONF_CH_ENTITY: ch,
            CONF_CYA_ENTITY: cya_reading,
            CONF_SALT_ENTITY: salt_reading,
            CONF_TDS_ENTITY: tds_reading,
            CONF_BORATES_ENTITY: borates_reading,
        }
        unused = [
            key
            for key, value in readings.items()
            if value is None and (key in REQUIRED_ENTITIES or self._entity_map.get(key))
        ]
        data.unused_readings = [READING_NAMES[key] for key in unused]
        data.reading_status = test_status
        contradicting = contradicting_readings(ph, ta, cya_reading, borates_reading)
        if contradicting:
            data.check_readings = [READING_NAMES[key] for key in contradicting]
            errors.append(f"Readings contradict: {', '.join(data.check_readings)}")
        if not test_rejected:
            if contradicting:
                data.reading_status = ReadingStatus.ALKALINITY_TOO_LOW
            elif unused:
                data.reading_status = ReadingStatus.READING_MISSING
        # The indices don't use free chlorine. Only LSI uses TDS.
        missing = [
            READING_NAMES[key]
            for key in unused
            if key not in (CONF_FC_ENTITY, CONF_TDS_ENTITY)
        ]

        if not missing:
            try:
                # We've verified these are not None above
                assert ph is not None
                assert temp_f is not None
                assert ta is not None
                assert ch is not None
                water = WaterChemistry(
                    ph=ph,
                    temperature_f=temp_f,
                    free_chlorine=fc or 0,
                    total_alkalinity=ta,
                    calcium_hardness=ch,
                    cyanuric_acid=cya,
                    salt=salt,
                    tds=tds,
                    borates=borates,
                )
                data.water = water
                has_tds = CONF_TDS_ENTITY not in unused

                # Calculate water balance indices
                data.csi = self._index("CSI", calculate_csi, water, data)
                if has_tds:
                    data.lsi = self._index("LSI", calculate_lsi, water, data)
                if data.csi is not None:
                    data.balance_state = self._determine_balance_state(data.csi)
                if data.not_calculated and data.reading_status in (
                    ReadingStatus.OK,
                    ReadingStatus.TEST_AGE_UNKNOWN,
                ):
                    data.reading_status = ReadingStatus.ALKALINITY_TOO_LOW

                # Calculate target water balance (what CSI/LSI would be with targets)
                target_water = WaterChemistry(
                    ph=self.target_ph,
                    temperature_f=temp_f,
                    free_chlorine=self.target_fc,
                    total_alkalinity=self.target_ta,
                    calcium_hardness=self.target_ch,
                    cyanuric_acid=self.target_cya,
                    salt=self.target_salt if self.is_saltwater else salt,
                    tds=tds,
                    # Without a borates sensor, assume the pool has none
                    borates=self.target_borates
                    if self._entity_map.get(CONF_BORATES_ENTITY)
                    else DEFAULT_BORATES,
                )
                data.target_csi = self._index(
                    "target CSI", calculate_csi, target_water, data
                )
                if has_tds:
                    data.target_lsi = self._index(
                        "target LSI", calculate_lsi, target_water, data
                    )
                if data.target_csi is not None:
                    data.target_balance_state = self._determine_balance_state(
                        data.target_csi
                    )
                if data.not_calculated:
                    errors.append(
                        f"Alkalinity too low for: {', '.join(data.not_calculated)}"
                    )

            except Exception as err:
                errors.append(f"Water balance calculation failed: {err}")
                _LOGGER.debug("Water balance calculation failed: %s", err)
        else:
            errors.append(f"No plausible reading for: {', '.join(missing)}")

        # Calculate FC/CYA ratio if we have FC
        if fc is not None and cya > 0:
            data.fc_cya_ratio = (fc / cya) * 100
            # TFP recommends minimum FC/CYA ratio of 7.5% for traditional pools
            # and lower for SWG pools
            min_ratio = 5.0 if self.is_saltwater else 7.5
            data.fc_is_adequate = data.fc_cya_ratio >= min_ratio
        elif fc is not None and cya_reading is not None:
            # No CYA means any FC is "adequate" but ratio is undefined
            data.fc_cya_ratio = None
            data.fc_is_adequate = fc > 0

        # Calculate dosing recommendations. A reading that contradicts others may be
        # wrong, so no dose uses it.
        self._calculate_doses(
            data,
            temp_f,
            None if CONF_PH_ENTITY in contradicting else ph,
            fc,
            None if CONF_TA_ENTITY in contradicting else ta,
            ch,
            None if CONF_CYA_ENTITY in contradicting else cya_reading,
            salt_reading,
            None if CONF_BORATES_ENTITY in contradicting else borates_reading,
        )

        data.errors = errors if errors else None
        return data

    def _get_temperature(self) -> float | None:
        """Get temperature in Fahrenheit, auto-converting from Celsius if needed."""
        entity_id = self._entity_map.get(CONF_TEMP_ENTITY)
        if not entity_id:
            return None

        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None

        try:
            value = float(state.state)
        except (ValueError, TypeError):
            return None

        # Check unit of measurement and convert if necessary
        unit = state.attributes.get("unit_of_measurement")
        if unit == UnitOfTemperature.CELSIUS:
            # Convert Celsius to Fahrenheit
            value = (value * 9 / 5) + 32

        return self._plausible(CONF_TEMP_ENTITY, value)

    @staticmethod
    def _plausible(key: str, value: float) -> float | None:
        """Return the value, or None if it can't be a real reading."""
        # Comparisons with NaN are false, so NaN is rejected too
        low, high = PLAUSIBLE_RANGES.get(key, (0, math.inf))
        return value if low <= value <= high and math.isfinite(value) else None

    def _get_numeric(self, key: str) -> float | None:
        """Get numeric value from entity state."""
        if key in self._ignored_keys:
            return None

        entity_id = self._entity_map.get(key)
        if not entity_id:
            return None

        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNKNOWN, STATE_UNAVAILABLE):
            return None

        try:
            value = float(state.state)
        except (ValueError, TypeError):
            return None

        return self._plausible(key, value)

    def _index(
        self,
        name: str,
        calculate: Callable[[WaterChemistry], float],
        water: WaterChemistry,
        data: PoolChemData,
    ) -> float | None:
        """Calculate one index, so that the others still work if it fails.

        It fails when CYA and borates make up all of the total alkalinity.
        """
        try:
            return calculate(water)
        except CalculationError as err:
            _LOGGER.debug("%s can't be calculated: %s", name, err)
            data.not_calculated.append(name)
            return None

    def _determine_balance_state(self, csi: float) -> WaterBalanceState:
        """Determine water balance state from CSI using TFP thresholds."""
        if csi < CSI_SEVERELY_CORROSIVE:
            return WaterBalanceState.SEVERELY_CORROSIVE
        if csi < CSI_BALANCED_LOW:
            return WaterBalanceState.SLIGHTLY_CORROSIVE
        if csi <= CSI_BALANCED_HIGH:
            return WaterBalanceState.BALANCED
        if csi <= CSI_SLIGHTLY_SCALING:
            return WaterBalanceState.SLIGHTLY_SCALING
        return WaterBalanceState.SEVERELY_SCALING

    def _calculate_doses(
        self,
        data: PoolChemData,
        temp_f: float | None,
        ph: float | None,
        fc: float | None,
        ta: float | None,
        ch: float | None,
        cya: float | None,
        salt: float | None,
        borates: float | None,
    ) -> None:
        """Calculate dosing recommendations."""
        volume = self.pool_volume

        # Without a borates sensor, assume the pool has none. If one is mapped but
        # has no reading, the acid dose is unknown.
        acid_borates = borates
        if borates is None and not self._entity_map.get(CONF_BORATES_ENTITY):
            acid_borates = DEFAULT_BORATES

        # pH/Acid dose
        if (
            self._is_dose_enabled(CONF_ENABLE_DOSE_ACID, DEFAULT_ENABLE_DOSE_ACID)
            and ph is not None
            and ta is not None
            and acid_borates is not None
        ):
            try:
                temp = temp_f or 80  # Default temp if not available
                data.dose_acid = calculate_ph_dose(
                    current_ph=ph,
                    target_ph=self.target_ph,
                    pool_gallons=volume,
                    total_alkalinity=ta,
                    temperature_f=temp,
                    borates=acid_borates,
                    chemical_type=self._get_acid_chemical_type(),
                )
            except Exception as err:
                _LOGGER.debug("pH dose calculation failed: %s", err)

        # Chlorine dose
        if (
            self._is_dose_enabled(
                CONF_ENABLE_DOSE_CHLORINE, DEFAULT_ENABLE_DOSE_CHLORINE
            )
            and fc is not None
        ):
            try:
                data.dose_chlorine = calculate_chlorine_dose(
                    current_fc=fc,
                    target_fc=self.target_fc,
                    pool_gallons=volume,
                    chemical_type=self._get_chlorine_chemical_type(),
                )
            except Exception as err:
                _LOGGER.debug("Chlorine dose calculation failed: %s", err)

        # Alkalinity dose
        if (
            self._is_dose_enabled(
                CONF_ENABLE_DOSE_ALKALINITY, DEFAULT_ENABLE_DOSE_ALKALINITY
            )
            and ta is not None
        ):
            try:
                data.dose_alkalinity = calculate_alkalinity_dose(
                    current_ta=ta,
                    target_ta=self.target_ta,
                    pool_gallons=volume,
                )
            except Exception as err:
                _LOGGER.debug("Alkalinity dose calculation failed: %s", err)

        # Calcium dose
        if (
            self._is_dose_enabled(CONF_ENABLE_DOSE_CALCIUM, DEFAULT_ENABLE_DOSE_CALCIUM)
            and ch is not None
        ):
            try:
                data.dose_calcium = calculate_calcium_dose(
                    current_ch=ch,
                    target_ch=self.target_ch,
                    pool_gallons=volume,
                )
            except Exception as err:
                _LOGGER.debug("Calcium dose calculation failed: %s", err)

        # CYA dose
        if (
            self._is_dose_enabled(CONF_ENABLE_DOSE_CYA, DEFAULT_ENABLE_DOSE_CYA)
            and cya is not None
        ):
            try:
                data.dose_cya = calculate_cya_dose(
                    current_cya=cya,
                    target_cya=self.target_cya,
                    pool_gallons=volume,
                )
            except Exception as err:
                _LOGGER.debug("CYA dose calculation failed: %s", err)

        # Salt dose (only for saltwater pools)
        if (
            self._is_dose_enabled(CONF_ENABLE_DOSE_SALT, DEFAULT_ENABLE_DOSE_SALT)
            and self.is_saltwater
            and salt is not None
        ):
            try:
                data.dose_salt = calculate_salt_dose(
                    current_salt=salt,
                    target_salt=self.target_salt,
                    pool_gallons=volume,
                )
            except Exception as err:
                _LOGGER.debug("Salt dose calculation failed: %s", err)

        # Borates dose
        if (
            self._is_dose_enabled(CONF_ENABLE_DOSE_BORATES, DEFAULT_ENABLE_DOSE_BORATES)
            and borates is not None
        ):
            try:
                data.dose_borates = calculate_borate_dose(
                    current_borates=borates,
                    target_borates=self.target_borates,
                    pool_gallons=volume,
                )
            except Exception as err:
                _LOGGER.debug("Borates dose calculation failed: %s", err)
