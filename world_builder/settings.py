"""Configurações compartilhadas do world builder."""

from dataclasses import dataclass


TICKS_PER_SECOND = 20
SEMITONES_PER_OCTAVE = 12
LANE_COUNT = SEMITONES_PER_OCTAVE  # uma pista por nome de nota (C, C#, ... B)
MAX_VELOCITY = 127

PLAYSOUND_MIN_PITCH = 0.5  # pitch mínimo aceito pelo playsound
PLAYSOUND_OCTAVES = 2  # cada som base cobre 2 oitavas (pitch 0.5 a 2.0)


@dataclass(frozen=True)
class Voice:
    """Registro da música: qual mob viaja e qual som toca ao passar."""

    name: str
    mob: str
    sound: str
    lowest_midi: int  # nota MIDI correspondente ao pitch 0.5 do som

    @property
    def highest_midi(self) -> int:
        return self.lowest_midi + PLAYSOUND_OCTAVES * SEMITONES_PER_OCTAVE


# Ordem obrigatória: do grave ao agudo. Cada voz cobre 2 oitavas (F# a F#).
VOICES = (
    Voice("low", "minecraft:pig", "minecraft:block.note_block.bass", 30),  # F#1-F#3
    Voice("mid", "minecraft:sheep", "minecraft:block.note_block.harp", 54),  # F#3-F#5
    Voice("high", "minecraft:chicken", "minecraft:block.note_block.flute", 66),  # F#4-F#6
)
