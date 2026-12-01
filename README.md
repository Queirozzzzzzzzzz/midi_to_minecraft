# world_builder

Generates a Minecraft Java (26.3) map where mobs in minecarts play the notes from a MIDI file.

## Requirements

* Python 3.10+
* `pip install -r requirements.txt` (required only for `build-sounds`)

## Commands

Run from `apps/world_builder`:

| Command | Function |
| --- | --- |
| `python -m world_builder analyze <midi>` | Summarizes tracks, note range, and polyphony |
| `python -m world_builder plan <midi>` | Shows how notes turn into carts |
| `python -m world_builder setup-pack` | Creates the base datapack in the world |
| `python -m world_builder build-map` | Generates the functions that build the map |
| `python -m world_builder build-sounds` | Generates the resource pack with animal sounds |
| `python -m world_builder build-datapack <midi>` | Generates the carts and song sounds |

Useful options: `--world`, `--origin X Y Z`, `--spacing`, `--runway`, `--extension`, `--camera-fov`, `--tracks`, `--seconds` (`build-datapack` only), `--length-ms`, and `--f0 ANIMAL=HZ` (`build-sounds` only).

## Workflow

1. `setup-pack`, `build-map`, `build-sounds`, and `build-datapack <midi>`
2. In-game, enable the `midinotes_sounds` resource pack under Options > Resource Packs
3. `/reload`
4. `/function notes:build`, `/function notes:camera`, and `/function notes:start`

To clean up: `/function notes:stop` and `/function notes:clear`.