"""Config flow for Pool Chemistry integration."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow as HAConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .const import (
    ACID_TYPE_OPTIONS,
    CHLORINE_TYPE_OPTIONS,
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
    CONF_SURFACE_TYPE,
    CONF_TA_ENTITY,
    CONF_TDS_ENTITY,
    CONF_TEMP_ENTITY,
    CONF_TEST_TIME_ENTITY,
    CONF_VOLUME_GALLONS,
    DEFAULT_ACID_TYPE,
    DEFAULT_CHLORINE_TYPE,
    DEFAULT_ENABLE_DOSE_ACID,
    DEFAULT_ENABLE_DOSE_ALKALINITY,
    DEFAULT_ENABLE_DOSE_BORATES,
    DEFAULT_ENABLE_DOSE_CALCIUM,
    DEFAULT_ENABLE_DOSE_CHLORINE,
    DEFAULT_ENABLE_DOSE_CYA,
    DEFAULT_ENABLE_DOSE_SALT,
    DEFAULT_MAX_TEST_AGE_DAYS,
    DOMAIN,
    MAX_TEST_AGE_DAYS_LIMIT,
    TEST_READINGS,
    PoolType,
    SurfaceType,
)

_LOGGER = logging.getLogger(__name__)

SOURCE_ENTITY_CONFIG = EntitySelectorConfig(domain=["sensor", "input_number"])


def _water_test_schema(
    current: Mapping[str, Any], entities: Mapping[str, Any]
) -> vol.Schema:
    """Return the form for the water test age.

    Only mapped readings can be live: one that is mapped later is a test result.
    """
    mapped = [key for key in TEST_READINGS if entities.get(key)]
    live = [key for key in current.get(CONF_LIVE_READINGS, []) if key in mapped]
    return vol.Schema(
        {
            vol.Optional(
                CONF_TEST_TIME_ENTITY,
                description={"suggested_value": current.get(CONF_TEST_TIME_ENTITY)},
            ): EntitySelector(
                EntitySelectorConfig(
                    filter=[
                        {"domain": "sensor", "device_class": "timestamp"},
                        {"domain": "input_datetime"},
                    ]
                )
            ),
            vol.Required(
                CONF_MAX_TEST_AGE_DAYS,
                default=current.get(CONF_MAX_TEST_AGE_DAYS, DEFAULT_MAX_TEST_AGE_DAYS),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=MAX_TEST_AGE_DAYS_LIMIT,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                    unit_of_measurement="days",
                )
            ),
            vol.Optional(CONF_LIVE_READINGS, default=live): SelectSelector(
                SelectSelectorConfig(
                    options=mapped,
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                    translation_key="live_readings",
                )
            ),
        }
    )


def _water_test_options(user_input: dict[str, Any]) -> dict[str, Any]:
    """Return the options to save. A cleared test time must replace the old one."""
    return {
        CONF_TEST_TIME_ENTITY: user_input.get(CONF_TEST_TIME_ENTITY),
        CONF_MAX_TEST_AGE_DAYS: int(user_input[CONF_MAX_TEST_AGE_DAYS]),
        CONF_LIVE_READINGS: user_input[CONF_LIVE_READINGS],
    }


class PoolChemConfigFlow(HAConfigFlow, domain=DOMAIN):
    """Handle a config flow for Pool Chemistry."""

    VERSION = 1
    MINOR_VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._data: dict[str, Any] = {}  # Pool info + entity mappings
        self._options: dict[str, Any] = {}  # Targets, chemicals, dosing toggles
        self._reconfigure_entry: ConfigEntry | None = None

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,  # noqa: ARG004
    ) -> OptionsFlowHandler:
        """Get the options flow for this handler."""
        return OptionsFlowHandler()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of the integration."""
        self._reconfigure_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        if self._reconfigure_entry is None:
            return self.async_abort(reason="reconfigure_failed")

        # Pre-populate data from existing entry
        self._data = dict(self._reconfigure_entry.data)
        self._options = dict(self._reconfigure_entry.options)

        return await self.async_step_reconfigure_pool(user_input)

    async def async_step_reconfigure_pool(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle pool reconfiguration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_reconfigure_entities()

        current = self._data

        return self.async_show_form(
            step_id="reconfigure_pool",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_POOL_NAME, default=current.get(CONF_POOL_NAME, "Pool")
                    ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
                    vol.Required(
                        CONF_VOLUME_GALLONS,
                        default=current.get(CONF_VOLUME_GALLONS, 15000),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=100,
                            max=1000000,
                            step=100,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement="gallons",
                        )
                    ),
                    vol.Required(
                        CONF_POOL_TYPE,
                        default=current.get(CONF_POOL_TYPE, PoolType.CHLORINE),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[pt.value for pt in PoolType],
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="pool_type",
                        )
                    ),
                    vol.Required(
                        CONF_SURFACE_TYPE,
                        default=current.get(CONF_SURFACE_TYPE, SurfaceType.PLASTER),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[st.value for st in SurfaceType],
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="surface_type",
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle entity reconfiguration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Filter out empty strings from optional entities
            filtered_input = {k: v for k, v in user_input.items() if v}
            # Remove any optional entities that were cleared
            for key in [
                CONF_CYA_ENTITY,
                CONF_SALT_ENTITY,
                CONF_TDS_ENTITY,
                CONF_BORATES_ENTITY,
            ]:
                if key in self._data and key not in filtered_input:
                    del self._data[key]
            self._data.update(filtered_input)

            # Another sensor counts as a test result until it is marked as live
            old = self._reconfigure_entry.data  # type: ignore[union-attr]
            self._options[CONF_LIVE_READINGS] = [
                key
                for key in self._options.get(CONF_LIVE_READINGS, [])
                if self._data.get(key) and self._data[key] == old.get(key)
            ]

            # The update listener reloads the entry. It only exists while the entry is
            # loaded.
            entry = self._reconfigure_entry
            assert entry is not None
            has_listener = bool(entry.update_listeners)
            self.hass.config_entries.async_update_entry(
                entry, data=self._data, options=self._options
            )
            if not has_listener:
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
            return self.async_abort(reason="reconfigure_successful")

        current = self._data
        sensor_selector = EntitySelector(SOURCE_ENTITY_CONFIG)

        # Build schema - optional fields without defaults to allow empty selection
        schema_dict: dict[vol.Marker, Any] = {
            vol.Required(
                CONF_TEMP_ENTITY, default=current.get(CONF_TEMP_ENTITY)
            ): sensor_selector,
            vol.Required(
                CONF_PH_ENTITY, default=current.get(CONF_PH_ENTITY)
            ): sensor_selector,
            vol.Required(
                CONF_FC_ENTITY, default=current.get(CONF_FC_ENTITY)
            ): sensor_selector,
            vol.Required(
                CONF_TA_ENTITY, default=current.get(CONF_TA_ENTITY)
            ): sensor_selector,
            vol.Required(
                CONF_CH_ENTITY, default=current.get(CONF_CH_ENTITY)
            ): sensor_selector,
            vol.Optional(CONF_CYA_ENTITY): sensor_selector,
            vol.Optional(CONF_SALT_ENTITY): sensor_selector,
            vol.Optional(CONF_TDS_ENTITY): sensor_selector,
            vol.Optional(CONF_BORATES_ENTITY): sensor_selector,
        }

        # Set suggested values for optional fields if they exist
        suggested_values: dict[str, Any] = {}
        for key in [
            CONF_CYA_ENTITY,
            CONF_SALT_ENTITY,
            CONF_TDS_ENTITY,
            CONF_BORATES_ENTITY,
        ]:
            if current.get(key):
                suggested_values[key] = current[key]

        return self.async_show_form(
            step_id="reconfigure_entities",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(schema_dict), suggested_values
            ),
            errors=errors,
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step - pool configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_required_entities()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_POOL_NAME, default="Pool"): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.TEXT)
                    ),
                    vol.Required(CONF_VOLUME_GALLONS): NumberSelector(
                        NumberSelectorConfig(
                            min=100,
                            max=1000000,
                            step=100,
                            mode=NumberSelectorMode.BOX,
                            unit_of_measurement="gallons",
                        )
                    ),
                    vol.Required(
                        CONF_POOL_TYPE, default=PoolType.CHLORINE
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[pt.value for pt in PoolType],
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="pool_type",
                        )
                    ),
                    vol.Required(
                        CONF_SURFACE_TYPE, default=SurfaceType.PLASTER
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[st.value for st in SurfaceType],
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="surface_type",
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_required_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the required entities step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_optional_entities()

        sensor_selector = EntitySelector(SOURCE_ENTITY_CONFIG)

        return self.async_show_form(
            step_id="required_entities",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TEMP_ENTITY): sensor_selector,
                    vol.Required(CONF_PH_ENTITY): sensor_selector,
                    vol.Required(CONF_FC_ENTITY): sensor_selector,
                    vol.Required(CONF_TA_ENTITY): sensor_selector,
                    vol.Required(CONF_CH_ENTITY): sensor_selector,
                }
            ),
            errors=errors,
        )

    async def async_step_optional_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the optional entities step."""
        if user_input is not None:
            # Filter out empty strings
            filtered_input = {k: v for k, v in user_input.items() if v}
            self._data.update(filtered_input)
            return await self.async_step_chemicals()

        sensor_selector = EntitySelector(SOURCE_ENTITY_CONFIG)

        return self.async_show_form(
            step_id="optional_entities",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_CYA_ENTITY): sensor_selector,
                    vol.Optional(CONF_SALT_ENTITY): sensor_selector,
                    vol.Optional(CONF_TDS_ENTITY): sensor_selector,
                    vol.Optional(CONF_BORATES_ENTITY): sensor_selector,
                }
            ),
        )

    async def async_step_chemicals(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the chemical types step."""
        if user_input is not None:
            self._options.update(user_input)
            return await self.async_step_dosing_sensors()

        return self.async_show_form(
            step_id="chemicals",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_ACID_TYPE, default=DEFAULT_ACID_TYPE
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=ACID_TYPE_OPTIONS,
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="acid_type",
                        )
                    ),
                    vol.Optional(
                        CONF_CHLORINE_TYPE, default=DEFAULT_CHLORINE_TYPE
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=CHLORINE_TYPE_OPTIONS,
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="chlorine_type",
                        )
                    ),
                }
            ),
        )

    async def async_step_dosing_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the dosing sensors enablement step."""
        if user_input is not None:
            self._options.update(user_input)
            return await self.async_step_water_test()

        is_saltwater = self._data.get(CONF_POOL_TYPE) == PoolType.SALTWATER

        schema_dict: dict[vol.Marker, Any] = {
            vol.Optional(CONF_ENABLE_DOSE_ACID, default=DEFAULT_ENABLE_DOSE_ACID): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_CHLORINE, default=DEFAULT_ENABLE_DOSE_CHLORINE
            ): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_ALKALINITY, default=DEFAULT_ENABLE_DOSE_ALKALINITY
            ): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_CALCIUM, default=DEFAULT_ENABLE_DOSE_CALCIUM
            ): bool,
            vol.Optional(CONF_ENABLE_DOSE_CYA, default=DEFAULT_ENABLE_DOSE_CYA): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_BORATES, default=DEFAULT_ENABLE_DOSE_BORATES
            ): bool,
        }

        # Only show salt dosing for saltwater pools
        if is_saltwater:
            schema_dict[
                vol.Optional(CONF_ENABLE_DOSE_SALT, default=DEFAULT_ENABLE_DOSE_SALT)
            ] = bool

        return self.async_show_form(
            step_id="dosing_sensors",
            data_schema=vol.Schema(schema_dict),
        )

    async def async_step_water_test(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the water test age step."""
        if user_input is not None:
            self._options.update(_water_test_options(user_input))
            # Create the config entry with data (pool info + entities)
            # and options (targets, chemicals, dosing toggles, water test)
            return self.async_create_entry(
                title=self._data[CONF_POOL_NAME],
                data=self._data,
                options=self._options,
            )

        return self.async_show_form(
            step_id="water_test",
            data_schema=_water_test_schema(self._options, self._data),
        )


class OptionsFlowHandler(OptionsFlow):
    """Handle options flow for Pool Chemistry integration."""

    def __init__(self) -> None:
        """Initialize options flow."""
        self._data: dict[str, Any] = {}

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,  # noqa: ARG002
    ) -> ConfigFlowResult:
        """Redirect to chemicals step (targets are now number entities)."""
        return await self.async_step_chemicals()

    async def async_step_chemicals(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure chemical types."""
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_dosing_sensors()

        current = self.config_entry.options

        return self.async_show_form(
            step_id="chemicals",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_ACID_TYPE,
                        default=current.get(CONF_ACID_TYPE, DEFAULT_ACID_TYPE),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=ACID_TYPE_OPTIONS,
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="acid_type",
                        )
                    ),
                    vol.Optional(
                        CONF_CHLORINE_TYPE,
                        default=current.get(CONF_CHLORINE_TYPE, DEFAULT_CHLORINE_TYPE),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=CHLORINE_TYPE_OPTIONS,
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="chlorine_type",
                        )
                    ),
                }
            ),
        )

    async def async_step_dosing_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure which dosing sensors to enable."""
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_water_test()

        current = self.config_entry.options
        is_saltwater = self.config_entry.data.get(CONF_POOL_TYPE) == PoolType.SALTWATER

        schema_dict: dict[vol.Marker, Any] = {
            vol.Optional(
                CONF_ENABLE_DOSE_ACID,
                default=current.get(CONF_ENABLE_DOSE_ACID, DEFAULT_ENABLE_DOSE_ACID),
            ): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_CHLORINE,
                default=current.get(
                    CONF_ENABLE_DOSE_CHLORINE, DEFAULT_ENABLE_DOSE_CHLORINE
                ),
            ): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_ALKALINITY,
                default=current.get(
                    CONF_ENABLE_DOSE_ALKALINITY, DEFAULT_ENABLE_DOSE_ALKALINITY
                ),
            ): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_CALCIUM,
                default=current.get(
                    CONF_ENABLE_DOSE_CALCIUM, DEFAULT_ENABLE_DOSE_CALCIUM
                ),
            ): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_CYA,
                default=current.get(CONF_ENABLE_DOSE_CYA, DEFAULT_ENABLE_DOSE_CYA),
            ): bool,
            vol.Optional(
                CONF_ENABLE_DOSE_BORATES,
                default=current.get(
                    CONF_ENABLE_DOSE_BORATES, DEFAULT_ENABLE_DOSE_BORATES
                ),
            ): bool,
        }

        # Only show salt dosing for saltwater pools
        if is_saltwater:
            schema_dict[
                vol.Optional(
                    CONF_ENABLE_DOSE_SALT,
                    default=current.get(
                        CONF_ENABLE_DOSE_SALT, DEFAULT_ENABLE_DOSE_SALT
                    ),
                )
            ] = bool

        return self.async_show_form(
            step_id="dosing_sensors",
            data_schema=vol.Schema(schema_dict),
        )

    async def async_step_water_test(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure how old a water test may be."""
        if user_input is not None:
            self._data.update(_water_test_options(user_input))
            # Target sliders can change while the options dialog is open.
            return self.async_create_entry(
                title="", data={**self.config_entry.options, **self._data}
            )

        return self.async_show_form(
            step_id="water_test",
            data_schema=_water_test_schema(
                self.config_entry.options, self.config_entry.data
            ),
        )
