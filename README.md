# Presence Simulator for Home Assistant

Presence Simulator is a **Home Assistant presence simulation integration** for vacation mode and away-from-home automation. It learns from Home Assistant history and replays realistic activity across selected lights, switches, media players, and covers while you are away.

The integration adds:

- `switch.presence_simulator` to start and stop simulated presence.
- `binary_sensor.presence_simulator_active` to expose whether simulation is currently running.
- `sensor.presence_simulator_next_action` to show the next scheduled action.

## How It Works

When the switch is turned on, Presence Simulator:

1. Stores the previous state of every configured entity.
2. Looks back through Home Assistant history for a compatible day:
   - Same weekday first.
   - For Monday to Friday, another weekday can be used as fallback.
   - Saturday only falls back to Saturday.
   - Sunday only falls back to Sunday.
3. Builds a replay plan from the state changes of that source day.
4. Applies a configurable random time variation to each action. The default is 10 minutes.
5. Replays the actions until the switch is turned off.
6. Restores the previous states captured when simulation started.

The integration requires at least one historical day with state changes for an entity. If no usable history exists for an entity, Presence Simulator will not act on that entity. This is important: newly added devices need real usage history before they can be simulated.

## Supported Domains

- `light`
- `switch`
- `media_player`
- `cover`

For lights and media players, the integration attempts to restore as much of the original state as Home Assistant services allow, including brightness, color attributes, volume, source, and media playback metadata when available.

## Important Behavior

Presence Simulator continues running until `switch.presence_simulator` is turned off. Manual changes made while the simulator is active are not protected in this version and may be overwritten by scheduled replay actions.

Manual-intervention protection and vacation scheduling are planned for a future version.

## Installation With HACS

1. Open HACS.
2. Add this repository as a custom repository.
3. Select category `Integration`.
4. Install `Presence Simulator`.
5. Restart Home Assistant.
6. Add the integration from **Settings > Devices & services**.

## Configuration

The integration is configured from the Home Assistant UI.

Options:

- Entities to simulate.
- Number of history days to inspect.
- Random time variation in minutes.

## Translations

The integration includes UI translations for:

- English
- Spanish
- Chinese
- German
- French
- Italian

## Current Limitations

- A minimum of one historical day is required per entity.
- Manual user changes are not preserved while the simulator is active.
- Vacation mode is not included in v1.
- Media player behavior depends heavily on what each device integration exposes through Home Assistant services.

## Development

Copy the `custom_components/presence_simulator` directory into your Home Assistant `custom_components` directory, then restart Home Assistant.
