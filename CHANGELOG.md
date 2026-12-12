# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.4.0] - 2026-12-12

### Added
- New sensor `Letzter Ladevorgang`: the energy of the last finished session, with duration, start and end as attributes. It also takes the energy that cloud meters report up to 10 minutes late. A finished session stored by 1.3.0 is carried over.

### Changed
- README and setup texts: a separate meter such as a Shelly is optional. The charger's own power and energy sensors work, including daily counters.
- Unplugging the car now resets charging time and charged energy, just like pressing Stop. Until now the values stayed until the next session.

### Fixed
- `Geladen` no longer drops to 0 when the energy counter restarts at zero while the car stays plugged in. The Alpha ESS EV counter does this every night.
- `Geladen` keeps its value while the energy sensor is unavailable. If the sensor is unavailable when a session starts, the meter's total is no longer counted as charged energy.
- ESPHome display: all colours were inverted on the real panel (dark background shown light, green button pink). `invert_colors` is `false` now; with `true` the ST7701S driver sends the panel's invert command.
- ESPHome display: taps landed in the wrong place – the GT911 touch controller reports 1024×600 instead of 480×480, so every touch was squeezed towards the top left and the Start/Stop button could be missed. The touchscreen is calibrated to 0–480 now.

## [1.3.0] - 2026-12-01

### Changed
- ESPHome display: smooth, anti-aliased text and icons (`bpp: 4`) instead of jagged edges. The firmware gets a little larger; the board has plenty of flash.

### Added
- ESPHome display: the hint at the top says what is missing, **Kein WLAN** (no Wi-Fi) or **Kein HA** (Home Assistant not connected), instead of the same red Wi-Fi icon for both.
- README: adding the display in Home Assistant is now its own setup step.
- CI: the ESPHome configuration is validated with `esphome config`.

## [1.2.0] - 2026-11-28

### Changed
- Card: looks like the other dashboard cards. It uses the normal card background, border and font of your theme, a single status line with the power next to it, and a 48 px button. Its height follows the content instead of 8 grid rows. *Paused* shows an amber icon. `display_style: true` keeps the dark colours of the garage display.
- README: same layout as the other projects (Marketplace and HACS buttons, contents, checklist, options table, troubleshooting) with preview images rendered from the real card in light and dark theme, English and German.

### Removed
- Card: the header row with title and clock. `title` and `show_clock` are no longer in the editor; existing configurations that set them keep working and are simply ignored.

## [1.1.1] - 2026-11-26

### Changed
- README: credits (evcc-garage-display, Material Design Icons, Montserrat) and a disclaimer for the named brands.
- Repository: CI jobs renamed (*HACS validation*, *Hassfest*, *Lint and tests*, *Card tests*), ruff lint, syntax check of the card file, current GitHub Actions versions, Dependabot, issue templates, README badges.

## [1.1.0] - 2026-11-17

### Added
- ESPHome display: **board temperature** sensor
  (`sensor.garage_display_board_temperature`, diagnostic, every 60 s,
  moving average). It helps you watch summer and winter extremes in the
  garage and trigger a warning automation.

## [1.0.0] - 2026-11-17

First release.

### Added
- **Integration "Garage Charger"**, set up in the UI. You pick the status
  sensor, the start and stop buttons, the charging power sensor and the
  energy meter.
- **Session sensors** `Ladedauer` (charging time) and `Geladen` (energy
  charged):
  - Background pauses (for example not enough PV) keep the session; the
    time only counts while actually charging.
  - Pressing **Stop** from anywhere resets both values.
  - Unplugging without Stop keeps the values until the next session starts.
  - The values survive Home Assistant restarts.
- **Dashboard card** `custom:garage-charger-card`:
  - **Loading:** the integration registers it as a Lovelace resource
    (storage mode), or uses extra script URLs for both frontend builds
    (YAML mode). There is no file to copy and no resource to add.
  - **Content:** status, power, clock, charging time, energy and one
    Start/Stop button.
  - **Look:** theme colours, or the dark garage-display look with
    `display_style: true`.
  - **Editor:** a visual editor, German/English text, and grid/sections
    sizes.
  - **Old devices:** it works on old WebViews (own scope, ES2019 syntax, no
    flex `gap`).
  - **Errors:** a missing configuration or a failed call is shown in the
    card, and the button is then disabled.
- **ESPHome firmware** for the Guition ESP32-4848S040C touch display, with
  the same Start/Stop logic.
- **Tests and CI:** session logic, card registration, websocket, card source
  rules, `node --test` card tests, HACS and hassfest checks.

[Unreleased]: https://github.com/yannick80/ha-garage-charger/compare/v1.4.0...HEAD
[1.4.0]: https://github.com/yannick80/ha-garage-charger/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/yannick80/ha-garage-charger/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/yannick80/ha-garage-charger/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/yannick80/ha-garage-charger/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/yannick80/ha-garage-charger/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/yannick80/ha-garage-charger/releases/tag/v1.0.0
