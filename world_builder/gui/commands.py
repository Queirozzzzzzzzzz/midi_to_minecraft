"""Montagem dos argumentos de cada comando a partir do formulário do app."""
from dataclasses import dataclass, fields
from pathlib import Path

from world_builder.minecraft.layout import Layout

DEFAULT_LAYOUT = Layout()
DEFAULT_LENGTH_MS = "350"

NEEDS_MIDI = ("analyze", "plan", "build-datapack")
PIPELINE = ("setup-pack", "build-map", "build-datapack")


@dataclass
class Form:
    midi: str = ""
    world: str = ""
    tracks: str = ""
    seconds: str = ""
    origin_x: str = str(DEFAULT_LAYOUT.origin_x)
    origin_y: str = str(DEFAULT_LAYOUT.origin_y)
    origin_z: str = str(DEFAULT_LAYOUT.origin_z)
    spacing: str = str(DEFAULT_LAYOUT.lane_spacing)
    runway: str = str(DEFAULT_LAYOUT.runway_length)
    extension: str = str(DEFAULT_LAYOUT.visual_extension)
    camera_fov: str = str(DEFAULT_LAYOUT.camera_fov)
    length_ms: str = DEFAULT_LENGTH_MS


INTEGER_FIELDS = ("origin_x", "origin_y", "origin_z", "spacing", "runway", "extension")
NUMBER_FIELDS = ("camera_fov", "length_ms")
OPTIONAL_NUMBER_FIELDS = ("seconds",)


def validate(commands: tuple[str, ...], form: Form) -> str | None:
    """Mensagem de erro para o usuário, ou None se o formulário está válido."""
    if any(command in NEEDS_MIDI for command in commands):
        if not form.midi.strip():
            return "Escolha um arquivo MIDI."
        if not Path(form.midi).is_file():
            return f"Arquivo MIDI não encontrado: {form.midi}"
    for name in INTEGER_FIELDS:
        if not _parses(getattr(form, name), int):
            return f"Valor inválido (número inteiro): {name}"
    for name in NUMBER_FIELDS + OPTIONAL_NUMBER_FIELDS:
        value = getattr(form, name)
        optional = name in OPTIONAL_NUMBER_FIELDS and not value.strip()
        if not optional and not _parses(value, float):
            return f"Valor inválido (número): {name}"
    return None


def build_argv(command: str, form: Form) -> list[str]:
    """Argumentos de linha de comando equivalentes ao formulário."""
    builders = {
        "analyze": _midi_args,
        "plan": _midi_args,
        "setup-pack": _world_args,
        "build-map": _layout_args,
        "build-sounds": _sound_args,
        "build-datapack": _datapack_args,
    }
    return builders[command](form)


def _parses(value: str, kind: type) -> bool:
    try:
        kind(value.strip())
    except ValueError:
        return False
    return True


def _optional(flag: str, value: str) -> list[str]:
    return [flag, value.strip()] if value.strip() else []


def _midi_args(form: Form) -> list[str]:
    return [form.midi, *_optional("--tracks", form.tracks)]


def _world_args(form: Form) -> list[str]:
    return _optional("--world", form.world)


def _layout_args(form: Form) -> list[str]:
    return [
        *_world_args(form),
        "--origin", form.origin_x.strip(), form.origin_y.strip(), form.origin_z.strip(),
        "--spacing", form.spacing.strip(),
        "--runway", form.runway.strip(),
        "--extension", form.extension.strip(),
        "--camera-fov", form.camera_fov.strip(),
    ]


def _sound_args(form: Form) -> list[str]:
    return ["--length-ms", form.length_ms.strip()]


def _datapack_args(form: Form) -> list[str]:
    return [*_midi_args(form), *_optional("--seconds", form.seconds), *_layout_args(form)]


FORM_FIELDS = tuple(field.name for field in fields(Form))
