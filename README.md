# ComfoConnect airflow

Read and change the airflow of each fan speed (away, low, medium, high) of a Zehnder ComfoAir Q from Home Assistant.

The [ComfoConnect integration](https://github.com/michaelarnauts/home-assistant-comfoconnect) keeps these airflows as
commissioning settings, changed on the unit's display or in the Zehnder app. This companion integration adds them as
four numbers on the ventilation unit's device, for those who want to tune them without the installer menu.

## Disclaimer

This is an unofficial, community project. It is not affiliated with, endorsed or supported by Zehnder, nor by the
authors of the ComfoConnect integration or of aiocomfoconnect. Zehnder, ComfoAir and ComfoConnect are trademarks of
their owners, used here only to name the hardware this integration works with.

These airflows are commissioning settings: an installer sets them so that the unit ventilates the home as designed
and as local regulations may require. A change is written to the unit, like one in the installer menu, and stays after
Home Assistant stops. Note the original values first, check with your installer if in doubt, and change them
occasionally rather than from automations that rewrite them every few minutes. You are responsible for the values you
set. The software is provided as is, without warranty of any kind (see the license), and you use it at your own risk.

This integration was developed with the help of AI (Claude, by Anthropic). Its maintainer reviewed it and tested it on
a ComfoAir Q600.

## Requirements

- Home Assistant 2026.8 or later.
- The [ComfoConnect integration](https://github.com/michaelarnauts/home-assistant-comfoconnect) based on aiocomfoconnect
  0.4.5 or later, set up and connected to a ComfoConnect LAN C. It is not in the HACS catalog: add its repository as a
  custom repository in HACS, or copy it by hand. The integration built into Home Assistant core, configured in YAML, is
  not supported.

This integration opens no connection of its own: it uses the session of the ComfoConnect integration. The LAN C accepts
one session at a time, so a second one would disconnect it.

## Installation

In HACS, add `https://github.com/jeanmoulart/ha-comfoconnect-airflow` as a custom repository of type *Integration*
and download **ComfoConnect airflow**. You can also copy `custom_components/comfoconnect_airflow` to the
`custom_components` folder of your configuration.

Restart Home Assistant, then add **ComfoConnect airflow** under **Settings** > **Devices & services**. With a single
bridge there is nothing to choose.

## Entities

| Entity | Fan speed |
|---|---|
| Airflow away | Away (0) |
| Airflow low | Low (1) |
| Airflow medium | Medium (2) |
| Airflow high | High (3) |

They are configuration numbers in m³/h, shown in a box rather than a slider so that a change is deliberate. Their range
and step are the ones the unit reports, so a value it would refuse can't be entered.

## How it works

- Every 30 seconds, like the numbers of the ComfoConnect integration, one request reads the four airflows.
- The limits of each speed are read with its value at startup, after a change, and when a poll finds a value changed on
  the unit or in the app, since the limits of one speed may depend on the others.
- Nothing is ever written except when you set a value. The new value shows at once. The unit refuses requests for a
  moment after a write, so the four airflows and their limits are read back after 1, 2 and 4 seconds, until it answers.

<!-- ha-marketplace:exclude-start -->
## Development

The tests run against a fake unit and a stand-in for the ComfoConnect integration, on the latest Home Assistant release
and on the oldest one this integration supports:

```sh
uv venv --python 3.14 && uv pip install -r requirements_test.txt && .venv/bin/python -m pytest
```

`requirements_test_oldest.txt` installs the oldest supported release instead.
<!-- ha-marketplace:exclude-end -->

## License

MIT
