# Onkyo Serial (RS-232) for Home Assistant

Control older Onkyo receivers from Home Assistant over their RS-232 port, with live state. Everything stays local.

Home Assistant's built-in Onkyo integration is network-only and supports network receivers from 2011 onward. This integration is for receivers with an RS-232 port, such as the 2008 TX-SR806, which has no Ethernet port.

This is an unofficial project, not affiliated with or endorsed by Onkyo.

## Tested receivers

| Model | Status |
|---|---|
| TX-SR806 | Tested on real hardware |
| TX-SR805 | Connects and reports state; center level stayed unknown |

Other Onkyo receivers from the same era use a similar command set, but they have not been tested. Inputs, listening modes and volume scaling may differ, and all of those can be changed in the integration's options. Please [open an issue](https://github.com/RyanMathewson/home-assistant-onkyo-serial/issues) to report whether your model works.

## Features

A `media_player` entity with:

- Power, volume up and down, setting a volume level, and mute
- Input selection and listening mode selection
- State that follows the front panel and the original remote
- Automatic reconnection after a restart, a reboot, or a lost adapter or cable
- A `send_command` action for any other ISCP command

Entities for audio settings, available while the receiver is on:

| Entity | Type | Values |
|---|---|---|
| Subwoofer level | `number` | -15 to +12 dB |
| Center level | `number` | -12 to +12 dB |
| Late Night | `select` | Off, Low, High, Auto (Dolby TrueHD only) |
| Re-EQ | `switch` | On or off |
| Display dimmer | `select` | Bright, Dim, Dark |

## Requirements

- A USB-to-RS-232 adapter on the Home Assistant host, or an ESPHome serial proxy (see below). A straight-through cable worked on the TX-SR806. If your receiver doesn't answer, try a null-modem adapter.
- Home Assistant 2026.10 or later. Only 2026.10 has been tested.

### Home Assistant in Docker

The adapter must be visible inside the container. The tested setup is a privileged container with the host's `/dev` mounted:

```yaml
services:
  homeassistant:
    privileged: true
    volumes:
      - /dev:/dev
```

A single `devices:` mapping can be enough, but it may go stale if the adapter is unplugged and returns under a different device number. Mounting `/dev` gives the container full access to the host's devices, so choose what suits your setup.

**If you have other USB serial devices, such as a Zigbee stick:** `/dev/ttyUSB` numbers can swap between reboots once there is more than one adapter. Use `/dev/serial/by-id/` paths for all of them, including in other containers such as Zigbee2MQTT.

### Over the network with an ESPHome serial proxy

The receiver does not have to be next to Home Assistant. Serial ports shared by an ESPHome device through a [serial proxy](https://esphome.io/components/serial_proxy/), such as the RS-232 ports of the Home Assistant Connect AUX-2, appear in the port list once the device is set up in the ESPHome integration. If the receiver never replies, try the other position of the port's TX/RX switch.

## Installation

### HACS

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=RyanMathewson&repository=home-assistant-onkyo-serial&category=integration)

Or search HACS for **Onkyo Serial (RS-232)**, download it, and restart Home Assistant.

### Manual

Copy `custom_components/onkyo_serial` into your Home Assistant `custom_components` folder and restart Home Assistant.

## Setup

Go to **Settings > Devices & services > Add integration** and search for **Onkyo Serial**. Choose the serial port, and pick a `/dev/serial/by-id/` path if one is listed, or a serial proxy port. Be careful to choose the RS-232 adapter rather than a Zigbee or Z-Wave stick.

The integration holds the port with an exclusive lock, so nothing else can use it at the same time. To test the port by hand, disable the integration first.

## Options

Select **Configure** on the integration to change:

| Option | Default | Meaning |
|---|---|---|
| Inputs | The TX-SR806's inputs | `CODE=Name` lines using `SLI` codes. Remove a line to hide an input. |
| Listening modes | The TX-SR806's modes seen so far | `CODE=Name` lines using `LMD` codes. |
| Top of the volume slider | 70 | The raw value at the slider's 100%, so a dragged slider can't reach full volume. |
| Raw value displayed as 0 dB | 82 | Used only for the `receiver_volume` attribute. |

To find a code, change the setting with the original remote and read the entity's `source_code` or `listening_mode_code` attribute. A code with no name shows as the raw code.

## Volume

- `volume_up` and `volume_down` send `MVLUP` and `MVLDOWN`, which move the TX-SR806 by 0.5.
- Setting a level uses `MVLxx`, which only sets whole numbers.
- The `receiver_volume` attribute shows the receiver's dB value. The receiver reports whole numbers, so at -39.5 it may read -40.0.
- The slider's cap does not limit the step commands or the original remote.

## Audio settings

- The receiver steps the subwoofer and center levels by 0.5 dB but reports and accepts whole dB only. At +11.5 it reports +11, and Home Assistant can only set whole numbers.
- The settings are checked about once a minute, so a change from the remote can take up to a minute to appear.
- The entities are unavailable while the receiver is in standby.
- The subwoofer and center levels are temporary adjustments. When the receiver goes to standby they return to the levels in its speaker setup menu. To change the level for good, use that menu.
- Late Night returns to Off at standby. Re-EQ and the dimmer keep their settings.
- Late Night Auto is only for Dolby TrueHD. With any other signal the receiver refuses it and keeps the current setting.
- The commands come from Onkyo's ISCP spec, version 1.15. Audyssey Dynamic EQ, Dynamic Volume and Music Optimizer got no reply on the TX-SR806.
- The TX-SR806 does not offer bass or treble over RS-232. It ignored `TFRQSTN`, `TFRB+4` and `TFRBUP`.

## Sending other commands

```yaml
action: onkyo_serial.send_command
target:
  entity_id: media_player.onkyo_receiver
data:
  command: LMDMOVIE
```

Leave off the `!1` prefix and the terminator. On the TX-SR806, `LMDMOVIE`, `LMDMUSIC` and `LMDGAME` step through groups of listening modes like the remote's buttons, and `LMDUP` and `LMDDOWN` also step.

## Behavior on the TX-SR806

- Commands end in a carriage return at 9600 8N1. Replies end in `0x1A` only and can arrive split.
- Input changes from the remote or front panel are not reported, so the integration polls the input every 5 seconds while the receiver is on. Other changes are reported at once.
- In standby the receiver doesn't answer volume or input queries.
- Any volume change also unmutes the receiver.
- Subwoofer and center levels are `SWL` or `CTL` plus a sign and one hex digit, such as `SWL+C` for +12 and `SWL-F` for -15.
- The listening modes available depend on the incoming signal and the input. A refused mode changes nothing and shows no error.
- Each input appears to remember its own listening mode.
- Selecting Pure Audio turns off the display and video circuitry, leaving only HDMI video.
- With the RS-232 cable pulled, the entity becomes unavailable after 30 seconds without a reply. With the USB adapter pulled, it becomes unavailable at once. It recovers on its own in both cases.

## Example

[examples/home_theater.yaml](examples/home_theater.yaml) is a package of scripts that drive the receiver and a projector together. Replace the entity IDs and the default input with your own.

## Development

The protocol tests use only the Python standard library:

```bash
python -m unittest discover -s tests
```

## License

[MIT](LICENSE)
