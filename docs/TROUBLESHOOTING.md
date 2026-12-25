# Troubleshooting

Common problems with Pool Chem and how to resolve them.

## Common Issues

### Integration Not Appearing After Installation

1. Verify the files are present at `config/custom_components/poolchem/`.
2. Check Home Assistant logs for errors mentioning `poolchem`.
3. Restart Home Assistant and try again.

### Sensors Show "Unknown" or "Unavailable"

1. Verify source sensors have valid numeric values (not "unavailable" or "unknown").
2. Confirm that all required sensors (temperature, pH, FC, TA, CH) are mapped and reporting.
3. Check the temperature sensor's `unit_of_measurement` attribute — it must be `°C` or `°F`.
4. Check that every reading is within the [plausible limits](CHEMISTRY.md#plausible-readings). Others
   count as missing. The cause is usually a sensor fault, or a pump that is off, but a pH outside 6-9
   can be real. If the pump is running, test it by hand right away.
5. Review Home Assistant logs for calculation errors.

### Stabilizer, Salt or Borates Dose Is Unavailable

These doses need a working sensor for that reading. A salt reading of 0 counts as no reading, because
some sensors report 0 while the pump is off. Map one with **Reconfigure**, or turn the
dose sensor off under **Configure**.

The stabilizer and borates doses are also unavailable when the readings
[contradict each other](CHEMISTRY.md#contradicting-readings).

### Reading Status Is Not OK

| `sensor.{pool}_reading_status` | Meaning | What to do |
|---|---|---|
| Water test too old | The last test is older than the limit | Test the water again |
| Test time missing or wrong | The test time has no value, or is in the future | Check the entity. If the time is in the future, correct the clock of the test device and test again |
| Reading missing | A sensor is offline, or its value is not [plausible](CHEMISTRY.md#plausible-readings) | Check the readings in the `unused_readings` attribute |
| Alkalinity too low for the stabilizer and borates | An index can't be calculated. The `not_calculated` attribute says which. If `check_readings` lists readings, they [contradict each other](CHEMISTRY.md#contradicting-readings): at least one is wrong, and the doses that use them are unavailable | Test the readings in `check_readings` again. If it is empty, only LSI is affected: use CSI |
| Test age unknown | No test time is set, so readings of any age are used | Set up the [water test age](CONFIGURATION.md#water-test-age) |

If `not_calculated` lists only target indices, the reason is your targets, not your readings: the target
alkalinity is too low for the target stabilizer and borates.

### Acid Dose Is Unavailable

The acid dose needs a [plausible reading](CHEMISTRY.md#plausible-readings) for pH, total alkalinity
and, if mapped, borates. These readings must also [fit together](CHEMISTRY.md#contradicting-readings).
Retest the water and check the sensors.

If your test doesn't measure borates, remove that sensor with **Reconfigure**. Only do this if the
pool has no borates: otherwise the acid dose will be too small.

### Calculations Seem Wrong

1. Verify source sensor units — temperature must be in °C or °F; concentrations must be in ppm.
2. Confirm pool volume is in gallons, not liters.
3. Review target chemistry values on the pool’s number entities.
4. Cross-check with the formulas in [CHEMISTRY.md](CHEMISTRY.md).

### Dosing Sensors Missing

Dosing sensors may be disabled in the options flow. Go to
**Settings → Devices & Services → Pool Chem → Configure** and enable the sensors you need.

### No Updates After Source Sensor Changes

The integration uses event-driven updates — it subscribes to state-change events for each mapped
entity. If updates stop:

1. Confirm source entities are still reporting state changes.
2. Reload the integration from **Settings → Devices & Services → Pool Chem → ⋮ → Reload**.

## Enabling Debug Logging

Add to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.poolchem: debug
```

Restart Home Assistant, reproduce the issue, then review logs at
**Settings → System → Logs**.

### Downloading Diagnostics

For detailed troubleshooting information:

1. Go to **Settings → Devices & Services**.
2. Find **Pool Chem** and click the three-dot menu.
3. Select **Download diagnostics**.

Include the diagnostics file when opening a bug report.

## Getting Help

If you are still stuck, open an issue at
<https://github.com/joyfulhouse/ha-poolchem/issues> with:

- Home Assistant version
- Integration version
- Steps to reproduce
- Relevant log entries
- Diagnostics file (if possible)
