"""Constants for Pool Chemistry integration."""

from __future__ import annotations

from datetime import timedelta
from enum import StrEnum
from typing import Final

DOMAIN: Final = "poolchem"
VERSION: Final = "0.3.0"

# Config entry keys - Pool configuration
CONF_POOL_NAME: Final = "pool_name"
CONF_VOLUME_GALLONS: Final = "volume_gallons"
CONF_POOL_TYPE: Final = "pool_type"
CONF_SURFACE_TYPE: Final = "surface_type"

# Config entry keys - Entity mapping
CONF_TEMP_ENTITY: Final = "temp_entity"
CONF_PH_ENTITY: Final = "ph_entity"
CONF_FC_ENTITY: Final = "fc_entity"
CONF_TA_ENTITY: Final = "ta_entity"
CONF_CH_ENTITY: Final = "ch_entity"
CONF_CYA_ENTITY: Final = "cya_entity"
CONF_SALT_ENTITY: Final = "salt_entity"
CONF_TDS_ENTITY: Final = "tds_entity"
CONF_BORATES_ENTITY: Final = "borates_entity"

# Config entry keys - Target overrides (options flow)
CONF_TARGET_PH: Final = "target_ph"
CONF_TARGET_FC: Final = "target_fc"
CONF_TARGET_TA: Final = "target_ta"
CONF_TARGET_CH: Final = "target_ch"
CONF_TARGET_CYA: Final = "target_cya"
CONF_TARGET_SALT: Final = "target_salt"
CONF_TARGET_BORATES: Final = "target_borates"

# Config entry keys - Chemical configuration (options flow)
CONF_ACID_TYPE: Final = "acid_type"
CONF_CHLORINE_TYPE: Final = "chlorine_type"
CONF_PH_UP_TYPE: Final = "ph_up_type"

# Config entry keys - Enabled dosing sensors (options flow)
CONF_ENABLE_DOSE_ACID: Final = "enable_dose_acid"
CONF_ENABLE_DOSE_CHLORINE: Final = "enable_dose_chlorine"
CONF_ENABLE_DOSE_ALKALINITY: Final = "enable_dose_alkalinity"
CONF_ENABLE_DOSE_CALCIUM: Final = "enable_dose_calcium"
CONF_ENABLE_DOSE_CYA: Final = "enable_dose_cya"
CONF_ENABLE_DOSE_SALT: Final = "enable_dose_salt"
CONF_ENABLE_DOSE_BORATES: Final = "enable_dose_borates"

# Config entry keys - Water test age (options flow)
CONF_TEST_TIME_ENTITY: Final = "test_time_entity"
CONF_MAX_TEST_AGE_DAYS: Final = "max_test_age_days"
CONF_LIVE_READINGS: Final = "live_readings"

# Required entity keys (for iteration)
REQUIRED_ENTITIES: Final = [
    CONF_TEMP_ENTITY,
    CONF_PH_ENTITY,
    CONF_FC_ENTITY,
    CONF_TA_ENTITY,
    CONF_CH_ENTITY,
]

# Optional entity keys (for iteration)
OPTIONAL_ENTITIES: Final = [
    CONF_CYA_ENTITY,
    CONF_SALT_ENTITY,
    CONF_TDS_ENTITY,
    CONF_BORATES_ENTITY,
]

# All entity keys
ALL_ENTITY_KEYS: Final = REQUIRED_ENTITIES + OPTIONAL_ENTITIES


class PoolType(StrEnum):
    """Pool sanitization types."""

    CHLORINE = "chlorine"
    SALTWATER = "saltwater"
    MINERAL = "mineral"


class SurfaceType(StrEnum):
    """Pool surface types."""

    PLASTER = "plaster"
    PEBBLE = "pebble"
    VINYL = "vinyl"
    FIBERGLASS = "fiberglass"
    PAINTED = "painted"


class WaterBalanceState(StrEnum):
    """Water balance states based on CSI thresholds (TFP methodology)."""

    SEVERELY_CORROSIVE = "severely_corrosive"  # CSI < -0.6
    SLIGHTLY_CORROSIVE = "slightly_corrosive"  # -0.6 <= CSI < -0.3
    BALANCED = "balanced"  # -0.3 <= CSI <= +0.3
    SLIGHTLY_SCALING = "slightly_scaling"  # +0.3 < CSI <= +0.6
    SEVERELY_SCALING = "severely_scaling"  # CSI > +0.6
    UNKNOWN = "unknown"  # Insufficient data


class ReadingStatus(StrEnum):
    """Whether the readings can be used, and if not, why."""

    OK = "ok"
    TEST_AGE_UNKNOWN = "test_age_unknown"  # No test time set up, readings are used
    TEST_TOO_OLD = "test_too_old"
    TEST_TIME_INVALID = "test_time_invalid"  # Missing, or in the future
    READING_MISSING = "reading_missing"  # Offline or not plausible
    ALKALINITY_TOO_LOW = "alkalinity_too_low"  # Readings contradict each other


# CSI thresholds for water balance state (TFP methodology)
CSI_SEVERELY_CORROSIVE: Final = -0.6
CSI_SLIGHTLY_CORROSIVE: Final = -0.3
CSI_BALANCED_LOW: Final = -0.3
CSI_BALANCED_HIGH: Final = 0.3
CSI_SLIGHTLY_SCALING: Final = 0.6

# Default target values (from pypoolchem traditional pool targets)
DEFAULT_TARGET_PH: Final = 7.5
DEFAULT_TARGET_FC: Final = 5.0
DEFAULT_TARGET_TA: Final = 80
DEFAULT_TARGET_CH: Final = 350
DEFAULT_TARGET_CYA: Final = 40
DEFAULT_TARGET_SALT: Final = 3200
DEFAULT_TARGET_BORATES: Final = 50  # 50ppm is a common target for borate users

# Default optional sensor values when not configured
DEFAULT_CYA: Final = 0
DEFAULT_SALT: Final = 0
DEFAULT_TDS: Final = 1000
DEFAULT_BORATES: Final = 0

# Lowest and highest reading that is used. Anything else counts as no reading, because
# it is more likely a sensor fault, or a pump that is off, than real water. The limits
# are wide on purpose: they catch faults, they are not targets.
# - pH: the range PoolMath accepts (troublefreepool.com/calc.html).
# - FC: twice the highest shock level in the TFP chart (39 ppm at CYA 100).
# - TA, CH, CYA: twice the LaMotte SpinTouch ranges (250, 800 and 150 ppm).
# - Borates: 1.5 times the SpinTouch range (80 ppm), above the highest target (100 ppm).
# - Salt, TDS: just above seawater (about 35,000 ppm).
# - Temperature: above freezing, up to the limit of pypoolchem. Spas run up to 104 F.
# TA, CH, salt and TDS are never 0 in pool water. FC, CYA and borates can be.
PLAUSIBLE_RANGES: Final[dict[str, tuple[float, float]]] = {
    CONF_TEMP_ENTITY: (33, 120),  # Fahrenheit
    CONF_PH_ENTITY: (6, 9),
    CONF_FC_ENTITY: (0, 80),
    CONF_TA_ENTITY: (1, 500),
    CONF_CH_ENTITY: (1, 1600),
    CONF_CYA_ENTITY: (0, 300),
    CONF_SALT_ENTITY: (1, 40000),
    CONF_TDS_ENTITY: (1, 40000),
    CONF_BORATES_ENTITY: (0, 120),
}

# Names shown to the user for readings that are not used
READING_NAMES: Final[dict[str, str]] = {
    CONF_TEMP_ENTITY: "temperature",
    CONF_PH_ENTITY: "pH",
    CONF_FC_ENTITY: "FC",
    CONF_TA_ENTITY: "TA",
    CONF_CH_ENTITY: "CH",
    CONF_CYA_ENTITY: "CYA",
    CONF_SALT_ENTITY: "salt",
    CONF_TDS_ENTITY: "TDS",
    CONF_BORATES_ENTITY: "borates",
}

# Readings that can come from a water test. They all count as test results unless the
# user marks them as live, so a sensor that is mapped later is covered too.
TEST_READINGS: Final = [key for key in READING_NAMES if key != CONF_TEMP_ENTITY]

# Free chlorine and pH change within days, and an old result recommends the same dose
# again after it was added. See docs/CONFIGURATION.md for the sources.
DEFAULT_MAX_TEST_AGE_DAYS: Final = 3
MAX_TEST_AGE_DAYS_LIMIT: Final = 60

# How far a test time may be in the future before it counts as wrong
TEST_TIME_TOLERANCE: Final = timedelta(hours=1)

# Sensor keys
SENSOR_READING_STATUS: Final = "reading_status"
SENSOR_CSI: Final = "csi"
SENSOR_LSI: Final = "lsi"
SENSOR_WATER_BALANCE: Final = "water_balance"
SENSOR_TARGET_CSI: Final = "target_csi"
SENSOR_TARGET_LSI: Final = "target_lsi"
SENSOR_TARGET_WATER_BALANCE: Final = "target_water_balance"
SENSOR_FC_CYA_RATIO: Final = "fc_cya_ratio"
SENSOR_DOSE_ACID: Final = "dose_acid"
SENSOR_DOSE_CHLORINE: Final = "dose_chlorine"
SENSOR_DOSE_ALKALINITY: Final = "dose_alkalinity"
SENSOR_DOSE_CALCIUM: Final = "dose_calcium"
SENSOR_DOSE_CYA: Final = "dose_cya"
SENSOR_DOSE_SALT: Final = "dose_salt"
SENSOR_DOSE_BORATES: Final = "dose_borates"

# Acid chemical types (mapped to pypoolchem ChemicalType)
ACID_MURIATIC_14_5: Final = "muriatic_14_5"
ACID_MURIATIC_28_3: Final = "muriatic_28_3"
ACID_MURIATIC_31_45: Final = "muriatic_31_45"
ACID_MURIATIC_34_6: Final = "muriatic_34_6"
ACID_DRY_ACID: Final = "dry_acid"

DEFAULT_ACID_TYPE: Final = ACID_MURIATIC_31_45

ACID_TYPE_OPTIONS: Final = [
    ACID_MURIATIC_14_5,
    ACID_MURIATIC_28_3,
    ACID_MURIATIC_31_45,
    ACID_MURIATIC_34_6,
    ACID_DRY_ACID,
]

# Chlorine chemical types (mapped to pypoolchem ChemicalType)
CHLORINE_BLEACH_6: Final = "bleach_6"
CHLORINE_BLEACH_8_25: Final = "bleach_8_25"
CHLORINE_BLEACH_10: Final = "bleach_10"
CHLORINE_BLEACH_12_5: Final = "bleach_12_5"
CHLORINE_CAL_HYPO_65: Final = "cal_hypo_65"
CHLORINE_CAL_HYPO_73: Final = "cal_hypo_73"
CHLORINE_DICHLOR: Final = "dichlor"
CHLORINE_TRICHLOR: Final = "trichlor"

DEFAULT_CHLORINE_TYPE: Final = CHLORINE_BLEACH_12_5

CHLORINE_TYPE_OPTIONS: Final = [
    CHLORINE_BLEACH_6,
    CHLORINE_BLEACH_8_25,
    CHLORINE_BLEACH_10,
    CHLORINE_BLEACH_12_5,
    CHLORINE_CAL_HYPO_65,
    CHLORINE_CAL_HYPO_73,
    CHLORINE_DICHLOR,
    CHLORINE_TRICHLOR,
]

# pH up chemical types
PH_UP_SODA_ASH: Final = "soda_ash"
PH_UP_BORAX: Final = "borax"

DEFAULT_PH_UP_TYPE: Final = PH_UP_SODA_ASH

PH_UP_TYPE_OPTIONS: Final = [
    PH_UP_SODA_ASH,
    PH_UP_BORAX,
]

# Default dosing sensor enablement
DEFAULT_ENABLE_DOSE_ACID: Final = True
DEFAULT_ENABLE_DOSE_CHLORINE: Final = True
DEFAULT_ENABLE_DOSE_ALKALINITY: Final = True
DEFAULT_ENABLE_DOSE_CALCIUM: Final = True
DEFAULT_ENABLE_DOSE_CYA: Final = True
DEFAULT_ENABLE_DOSE_SALT: Final = False  # Only for saltwater pools
DEFAULT_ENABLE_DOSE_BORATES: Final = False  # Not all pools use borates
