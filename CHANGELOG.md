# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-23

### Upgrade

- **Dose values change a lot.** Recheck any automation, notification or dashboard that uses them.
  Test the water before dosing, and follow the product label.
- Existing pools and targets need no migration. If you dose with dry acid, cal-hypo, dichlor or
  trichlor, Home Assistant pauses long-term statistics for that sensor until you accept the new unit
  under Settings > System > Repairs.

### Fixed

- Acid doses were about 60 times too small. pypoolchem 0.1.1 used water temperature where the
  formula needs pH. The integration now requires pypoolchem 0.2.0.
- The acid dose is 0 when pH is below target. It used to show an amount of acid, which would have
  lowered pH further.
- Liquid chlorine doses were too small and rise by about 22-28%. Cal-hypo doses rise by about 12%.
- LSI was 0.4 too high. CSI and the water balance state do not change.
- Stabilizer, salt and borates doses are unavailable when there is no reading. They used to assume
  0 ppm and recommend a full dose, including while a mapped sensor was offline. A salt reading of 0
  also counts as no reading, because some sensors report 0 while the pump is off.
- Dry acid and solid chlorine doses use ounces by weight. They were labelled as fluid ounces.
- The `amount_volume` attribute is in cups. It held fluid ounces labelled as cups. Trichlor no longer
  has this attribute, because its volume is not known.
- NaN, infinite and negative source values are ignored.
- A pH reading outside 6-9 is treated as missing, so CSI, LSI and their target values are
  unavailable, and both water balance sensors are unknown. A probe reading 0 used to show a CSI of
  about -7.5. An alert on `severely_corrosive` no longer fires for such readings.
- There is no acid dose when pH is outside 6-9, total alkalinity is above 500 ppm, borates are
  above 120 ppm, or a mapped borates sensor is offline. A faulty reading could otherwise recommend
  gallons of acid.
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
[Unreleased]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.1.0...v0.1.1
[0.1.0-rc.3]: https://github.com/joyfulhouse/ha-poolchem/compare/v0.1.0-rc1...v0.1.0-rc.3
[0.1.0-rc1]: https://github.com/joyfulhouse/ha-poolchem/releases/tag/v0.1.0-rc1
