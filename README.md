<p align="center">
  <a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=yannick80&repository=ha-garage-charger&category=integration">
    <img alt="Open in the Home Assistant Marketplace" src="https://my.home-assistant.io/badges/marketplace_repository.svg"/>
  </a>
</p>
<p align="center">
  <a href="https://github.com/yannick80/ha-garage-charger/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/yannick80/ha-garage-charger?label=release"/></a>
  <a href="https://www.home-assistant.io"><img alt="HA 2024.11+" src="https://img.shields.io/badge/HA-2024.11%2B-blue.svg"/></a>
  <a href="https://github.com/yannick80/ha-garage-charger/actions/workflows/validate.yml"><img alt="Validate" src="https://img.shields.io/github/actions/workflow/status/yannick80/ha-garage-charger/validate.yml?branch=main&label=validate"/></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/yannick80/ha-garage-charger.svg"/></a>
</p>

# Garage Charger

A Home Assistant integration and dashboard card for a **wallbox in the garage**, plus a matching **ESPHome touch display** for the wall. It counts charging time and charged energy per session and gives you one big Start/Stop button.

Built for an **Alpha ESS** wallbox (via [homeassistant-alphaESS](https://github.com/CharlesGillanders/homeassistant-alphaESS)) whose integration also reports the charging power. A separate meter such as a **Shelly 3EM-63T Gen3** is optional. It works with any charger whose status sensor reports `preparing` / `charging` / … and that exposes start and stop button entities.

![The card in light and dark theme: plugged in and ready, charging at 7.4 kW, no vehicle, paused for lack of PV, and the dark garage-display colours](docs/preview.png)

<!-- ha-marketplace:exclude-start -->
**Contents:**
[What you get](#what-you-get) ·
[Before you start](#before-you-start) ·
[Installation](#installation) ·
[Set up](#set-up) ·
[Dashboard card](#dashboard-card) ·
[Charging sessions](#charging-sessions) ·
[ESPHome display](#esphome-display-optional) ·
[Troubleshooting & FAQ](#troubleshooting--faq) ·
[For developers](#for-developers)
<!-- ha-marketplace:exclude-end -->

## What you get

- **Three sensors per charger:** charging time (`Ladedauer`) and charged energy (`Geladen`, kWh) of the current session, and the last finished session (`Letzter Ladevorgang`, kWh). They pause with the charger and survive restarts.
- **A dashboard card** with status, power, charging time, energy and one big Start/Stop button. It ships with the integration and is registered automatically: no second repository, no resource to add, no file to copy.
- **Looks like a normal Home Assistant card:** theme background, border and fonts, the same sizes as other cards, height follows the content. `display_style: true` switches to the dark colours of the garage display.
- **A visual editor:** pick the charger and the look.
- **Works on old wall tablets** and WebViews (legacy-safe JavaScript).
- **German and English**, following the Home Assistant language.
- **An optional ESPHome display** with the same look for a 4″ touch panel in the garage.

<details>
<summary>German interface (Deutsch)</summary>

![Die Karte auf Deutsch, helles und dunkles Theme](docs/preview-de.png)

</details>

## Before you start

- [ ] **Home Assistant 2024.11 or newer.**
- [ ] **A charger in Home Assistant** with a **status** sensor (`available`, `preparing`, `charging`, …) and **start** and **stop** button entities.
- [ ] **A power sensor and an energy meter** for the wallbox. The Alpha ESS integration provides both. A separate meter (e.g. a Shelly 3EM-63T Gen3 in the distribution board) is optional: it reports within seconds and without the cloud, instead of about every 2 minutes.

<!-- ha-marketplace:exclude-start -->
## Installation

### Home Assistant 2026.11 and newer (Marketplace)

**One click:** select this button, then confirm in your Home Assistant.

[![Open Marketplace repository on My Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=yannick80&repository=ha-garage-charger&category=integration)

**Or by hand:**

1. In Home Assistant, go to **Settings** > **Marketplace**.
2. In the upper-right corner, select **Add from link**.
3. Under **GitHub link**, enter `https://github.com/yannick80/ha-garage-charger`. If Home Assistant asks for the type, choose **Integration**.
4. Open Garage Charger and select **Install**.
5. Restart Home Assistant.

### Home Assistant 2026.10 and older (HACS)

[![Open in HACS on My Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=yannick80&repository=ha-garage-charger&category=integration)

1. Open **HACS** in the sidebar.
2. Select the three dots in the upper-right corner, then **Custom repositories**.
3. Enter `https://github.com/yannick80/ha-garage-charger`, choose the type **Integration**, and select **Add**.
4. Open Garage Charger and select **Download**.
5. Restart Home Assistant.

### Manual installation

1. Download the source code of the [latest release](https://github.com/yannick80/ha-garage-charger/releases/latest).
2. Copy the folder `custom_components/garage_charger` to `config/custom_components/` (create the folder if it does not exist).
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Set up

1. Go to **Settings** > **Devices & services** > **Add integration** and search for **Garage Charger**.
2. Pick:
   - the charger **status** sensor (e.g. `sensor.<serial>_ev_charger_status`),
   - the charger **start** and **stop** buttons (e.g. `button.<serial>_start_charging` / `_stop_charging`),
   - the **charging power** sensor (e.g. `sensor.<serial>_electric_vehicle_power_one`, or `sensor.<shelly>_total_active_power`),
   - the **energy** meter of the wallbox (e.g. `sensor.<serial>_daily_ev_charging_energy`, or `sensor.<shelly>_total_active_energy`).

With the name "Garage" this creates `sensor.garage_ladedauer`, `sensor.garage_geladen` and `sensor.garage_letzter_ladevorgang`. You can change the entities later under **Configure**.

## Dashboard card

The integration registers the card itself as a dashboard resource (visible under **Settings** > **Dashboards** > **Resources**; do not remove it).

1. Open a dashboard, select the pencil, then **Add card**.
2. Search for **Garage Charger Card**. The editor selects the first configured charger and takes all entities from the integration.

In YAML:

```yaml
type: custom:garage-charger-card
entry_id: <id of the Garage Charger entry>   # filled in by the editor
```

| Option | Default | Description |
|---|---|---|
| `entry_id` | – | The Garage Charger entry. The editor fills in the first one. |
| `display_style` | `false` | Dark colours of the garage display instead of your theme colours |
| `status_entity`, `power_entity`, `start_button`, `stop_button`, `duration_entity`, `energy_entity` | from the integration | Override a single entity. Cards that list the entities explicitly keep working. |

The card has no header row. `title` and `show_clock` from older configurations are ignored.

If something is missing, the card shows a hint and disables the button. It never guesses an entity.

### Start / Stop logic

| Charger status | Text | Button |
|---|---|---|
| `available` | No vehicle connected | Start, disabled |
| `preparing` | Plugged in – ready | **Start charging** |
| `charging` | Charging | **Stop charging** |
| `suspended_evse` | Paused – not enough PV | **Stop charging** |
| `suspended_ev` | Paused by vehicle | **Stop charging** |
| `finishing` / `faulted` / other | Charging finished / Charger fault / Charger offline | disabled |

Cloud chargers report a new status with a delay. After a tap the button shows *Please wait…* until the status changes, at most 2 minutes. The display uses the same logic.

## Charging sessions

- **Start:** a session starts at the first change to `charging`.
- **Background pauses:** the session continues through pauses (e.g. the wallbox stops for lack of PV). Time only counts while actually charging.
- **Stop button:** pressing Stop anywhere (display, dashboard, app) resets both values to zero.
- **Unplugging the car:** resets both values, just like Stop.
- **Last session:** `Letzter Ladevorgang` keeps the energy of the finished session, with `duration_minutes`, `started` and `ended` as attributes. Cloud meters lag behind, so it still takes late energy for up to 10 minutes.
- **Energy meter:** any counter works, including ones that restart at zero every day, such as the Alpha ESS EV counter. The charged energy keeps adding up past midnight and through short dropouts.
- **Restarts:** the values survive Home Assistant restarts.

## ESPHome display (optional)

![The garage display: ready, charging, paused for lack of PV, no vehicle](docs/screenshot-states.png)

You need a **Guition ESP32-4848S040C** (ESP32-S3, 4″ 480×480 IPS, capacitive touch), the same board as evcc-garage-display.

1. Set the entity IDs under `substitutions` in [`esphome/garage-display.yaml`](esphome/garage-display.yaml).
2. Create a device in the ESPHome Device Builder and paste the YAML. Add the values from `secrets.yaml.example` to your secrets.
3. Flash the first time over USB-C. Later updates go over Wi-Fi.
4. In Home Assistant, go to **Settings** > **Devices & services**. ESPHome shows **Garage Display** as discovered: select **Add** and enter the `api_key` from your secrets. If nothing is discovered (for example in another VLAN), add the ESPHome integration with the display's IP address.
5. Open **ESPHome** > **Garage Display** > **Configure**, and enable **Allow the device to perform Home Assistant actions**.

How the display behaves:

- The screen turns off after 120 s, but never while charging. The first touch only wakes it.
- Any status change wakes the screen.
- A red hint at the top says what is missing: **Kein WLAN** (no Wi-Fi) or **Kein HA** (Wi-Fi is fine, but Home Assistant is not connected, for example because the display is not added under **Settings** > **Devices & services** > **ESPHome** yet).
- `sensor.garage_display_board_temperature` reports the chip temperature every minute (a 5-minute moving average). It runs a few °C above the air around the board, so it shows summer and winter extremes in the garage.

Example warning (the threshold is a suggestion: LCD panels of this class are typically rated to about 60–70 °C):

```yaml
automation:
  - alias: Garage display too hot
    triggers:
      - trigger: numeric_state
        entity_id: sensor.garage_display_board_temperature
        above: 60
        for: "00:10:00"
    actions:
      - action: notify.notify
        data:
          message: "Garage display at {{ states('sensor.garage_display_board_temperature') }} °C"
```

### Mounting in a garage

- **Not directly on sheet metal:** use a wooden or plastic backing plate with an air gap, out of direct sun, not above the parking space.
- **Keep it powered:** the board's own heat helps against condensation.
- **Power:** use a certified 5 V source, for example a USB-C wall-socket insert or a DIN-rail power supply. Plan for at least 5 V / 1 A.

### Hardware note

The optional Shelly 3EM-63T Gen3 goes into the distribution board on the wallbox supply. **That is mains work and must be done by a qualified electrician.**

## Troubleshooting & FAQ

### The card says "Custom element doesn't exist"

1. Open `/garage_charger/garage-charger-card.js` in the browser. A 404 means the integration is not loaded.
2. **Settings** > **Dashboards** > **Resources** should list `/garage_charger/garage-charger-card.js?v=…` with type *JavaScript module*.
3. Reload with the cache cleared (Ctrl+Shift+R). In the companion app or on a wall display, clear the frontend cache.

### The card shows "Missing entities"

Open the integration, select **Configure**, and add the entities the hint names. Installs from before v1.0.0 need the **start button** and the **charging power** sensor added this way.

### I added the card as a resource by hand before v1.0.0

Remove `/local/garage-charger-card.js` under **Settings** > **Dashboards** > **Resources**. The integration loads the card itself and logs a warning while the old entry exists.

### The button stays on "Please wait…"

The charger has not reported a new status yet. Cloud chargers take about a minute; after 2 minutes the button is usable again. If the press itself fails, the card shows the error under the button.

Issues: [github.com/yannick80/ha-garage-charger/issues](https://github.com/yannick80/ha-garage-charger/issues/new/choose). Please include the integration version, Home Assistant version, your charger and the card YAML.

## For developers

```bash
pip install -r requirements_test.txt
ruff check custom_components tests
pytest                      # integration, card registration, card source rules
node --test tests/*.mjs     # card behaviour (no npm dependencies)
```

Preview images: `sh docs/render-previews.sh` (Google Chrome and Python 3). See [AGENTS.md](AGENTS.md) for the rules this repo follows and [CHANGELOG.md](CHANGELOG.md) for what changed.

## Credits

- Inspired by [evcc-garage-display](https://github.com/tobymarks/evcc-garage-display) by [tobymarks](https://github.com/tobymarks). No code is shared: that project is a PlatformIO firmware for evcc, this one an ESPHome configuration for Home Assistant.
- Icons in the card and on the display: [Material Design Icons](https://pictogrammers.com/library/mdi/) (Pictogrammers Free License). The display downloads the icon font and [Montserrat](https://fonts.google.com/specimen/Montserrat) (SIL Open Font License) when ESPHome builds the firmware; neither is stored in this repository.

## Disclaimer

This project is independent and not affiliated with, endorsed by, or supported by Alpha ESS Co., Ltd., Shelly Group or the evcc project. The names are used only to say which devices and projects it works with. The repository contains no logos or other artwork of these companies.

## License

[MIT](LICENSE)
