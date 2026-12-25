# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.1] - 2026-12-24

### Upgrade

- **Doses can now disappear.** If the stabilizer and borates readings add up to all of the measured
  alkalinity or more, at least one reading is wrong. Doses that use these readings are then unavailable:
  acid, baking soda, and stabilizer or borates if that reading is above 0. They used to be shown, and could
  be far too high. **Reading Status** gives the reason, and its `check_readings` attribute lists what to test
  again. In all other cases, doses don't change.

### Fixed

- No dose uses readings that contradict each other. For example, a borates sensor that read 100 ppm in a
  pool without borates made the acid dose 12 times too high. Most wrong readings still can't be noticed,
  so test again before a large dose. See
  [Contradicting Readings](docs/CHEMISTRY.md#contradicting-readings).
- Water Balance no longer becomes unknown when only LSI can't be calculated.
- **Reading Status** said OK when an index couldn't be calculated. It now gives the reason, and its
  `not_calculated` attribute lists the missing indices.
- **Reconfigure** reloads the integration once instead of twice. Home Assistant 2026.12 logs a warning
  about the old way.

## [0.3.0] - 2026-12-24

### Upgrade

- **Set the time of the last water test after updating.** Open **Configure** on the integration and choose
  it in the last step. For a SpinTouch, choose **Report Time**. Until you do, results of any age still
  give a dose, and Home Assistant shows a notice under **Settings > System > Repairs**.
- **The test time applies to all readings that are not live.** After a test of only some readings, the
  old ones count as new too and can give a wrong dose. See
  [Water Test Age](docs/CONFIGURATION.md#water-test-age).
- **LSI values drop, although the water is the same.** Without a TDS or salt sensor, LSI is about 0.10
  lower. At 3200 ppm salt, it is about 0.27 lower. Check automations and alerts that use LSI. Doses,
  CSI and the water balance state don't change because of this.

### Added

- Old water tests no longer have to lead to a dose. Once the test time is set, results older than 3 days,
  or the number of days you set, are not used. The doses and indices that need them are unavailable (#8).
- A **Reading Status** sensor says why values are unavailable: the water test is too old, its time is
  missing or wrong, or a reading is missing.
- You can mark readings from a permanent sensor, such as a pH probe, as live. They have no age limit.

### Changed

- LSI accounts for total dissolved solids, using the TDS or the salt reading, whichever is higher. It
  used to assume about 500 ppm. The integration now requires pypoolchem 0.3.x.
- LSI and target LSI are unavailable when a TDS sensor is set up but is offline, or reads 0 or another
  value that can't be real.
- The `tds` attribute of LSI shows the value that LSI uses, which can be the salt reading.

## [0.2.0] - 2026-12-23

### Upgrade

- **Dose values change a lot, acid most of all.** Acid doses rise about 50 times without borates, and
  about 500 times with 50 ppm borates. For pH 7.8 to 7.6 in 10,000 gal at TA 100, with 31.45% acid:

  | Borates | 0.1.1 | 0.2.0 |
  |---|---|---|
  | 0 ppm | 0.11 fl oz | 5.93 fl oz |
  | 50 ppm | 0.03 fl oz | 16.63 fl oz |

- Before you use a dose: test the water, compare the dose with another calculator and the product
  label, add part of it, let it mix, and test again. Old readings give wrong doses, and with borates
  in the water the borates reading matters most.
- Recheck any automation, notification or dashboard that uses these values.
- Existing pools and targets need no migration. If you dose with dry acid, cal-hypo, dichlor or
  trichlor, Home Assistant pauses long-term statistics for that sensor until you accept the new unit
  under Settings > System > Repairs.

### Fixed

- Acid doses were far too small. pypoolchem 0.1.1 used water temperature where the
  formula needs pH. The integration now requires pypoolchem 0.2.x. Version 0.3 or
  later is not installed without an integration update.
- The acid dose is 0 when pH is below target. It used to show an amount of acid, which would have
  lowered pH further.
- Liquid chlorine doses were too small and rise by about 22-28%. Cal-hypo doses rise by about 12%.
- LSI was 0.4 too high. CSI and the water balance state do not change.
- Stabilizer, salt and borates doses are unavailable when there is no reading. They used to assume
  0 ppm and recommend a full dose, including while a mapped sensor was offline.
- Dry acid and solid chlorine doses use ounces by weight. They were labelled as fluid ounces.
- The `amount_volume` attribute is in cups. It held fluid ounces labelled as cups. Trichlor no longer
  has this attribute, because its volume is not known.
- Readings that can't be real count as missing, and so does a mapped sensor that is offline. There is
  then no dose, CSI or LSI that depends on them, and both water balance sensors are unknown. The
  limits are in [CHEMISTRY.md](docs/CHEMISTRY.md#plausible-readings). For example, a pH probe that
  reads 0 while the pump is off used to show a CSI of about -7.5.
- CSI and LSI no longer assume 0 ppm for a mapped stabilizer, salt or borates sensor without a
  reading. The default is only used when no sensor is mapped.
- Target CSI no longer assumes 50 ppm borates in a pool without a borates sensor.
- An alert on `severely_corrosive` does not fire when the pH reads outside 6-9, because the state is
  then `unknown`.
- The borates dose now has a note with the muriatic acid that borax needs to offset its pH rise.
- `input_number` helpers can be selected as sources, as documented.
- The device page shows the right version and links to this repository.

## [0.1.1] - 2026-12-14

### Upgrade

- Requires Home Assistant 2025.2 or newer for the Python 3.13 library dependency and the options API.
- Update through HACS and restart Home Assistant. Existing pools and saved targets need no migration.
- To roll back, restore v0.1.0 and restart. That version cannot open Options on newer Home Assistant releases.

### Added

- GitHub Actions CI: Ruff, mypy, pytest, HACS and hassfest validation on every push and pull request.

### Fixed

- Saving Options preserves target changes made with number entities while the dialog was open.
- Options flow no longer assigns `config_entry` in `__init__` (read-only in current Home Assistant).
- Coordinator tests set the config entry up through Home Assistant instead of calling the
  coordinator directly, matching the `async_config_entry_first_refresh` contract.

## [0.1.0-rc.3] - 2025-12-02

### Added

- Interactive target configuration using number entity sliders in the options flow.
- Reconfiguration support and borate dosing sensor.
- Target chemistry values, chemical type selection, and per-sensor enable/disable toggles.
- Brand images for the Home Assistant brands repository.

### Changed

- Replaced static target configuration steps with number entity sliders.

## [0.1.0-rc1] - 2025-12-02

### Added

- Initial release of the Pool Chemistry integration.
- CSI (Calcium Saturation Index) and LSI (Langelier Saturation Index) water balance sensors.
- FC/CYA ratio monitoring sensor.
- Dosing recommendation sensors: acid, chlorine, baking soda, calcium chloride, cyanuric acid, and salt.
- Multi-step UI configuration flow (pool config → required sensors → optional sensors).
- Event-driven updates via `async_track_state_change_event` — no polling.
- Graceful degradation when source sensors are unavailable.
- Diagnostics support for troubleshooting.

<!-- Version comparison links -->
[Unreleased]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.1.0...v0.1.1
[0.1.0-rc.3]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.1.0-rc1...v0.1.0-rc.3
[0.1.0-rc1]: https://github.com/joyfulhouse/ha-poolchem/releases/tag/v0.1.0-rc1
