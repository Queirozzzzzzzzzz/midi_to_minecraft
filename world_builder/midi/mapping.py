"""Converte notas MIDI em carrinhos: pista (nome da nota) + mobs (registro) + som."""

from collections import defaultdict
from dataclasses import dataclass

from world_builder.midi.reader import MidiError, Note, parse_midi
from world_builder.settings import (
    LANE_COUNT,
    MAX_VELOCITY,
    PLAYSOUND_MIN_PITCH,
    SEMITONES_PER_OCTAVE,
    TICKS_PER_SECOND,
    VOICES,
    Voice,
)


@dataclass(frozen=True)
class Rider:
    """Um mob dentro do carrinho; toca uma nota ao passar pelo command block."""

    voice: Voice
    midi_pitch: int  # nota efetivamente tocada (após ajuste de oitava)
    octave_shift: int  # semitons deslocados para caber nas vozes (0 = nenhum)
    playsound_pitch: float
    volume: float


@dataclass(frozen=True)
class Cart:
    """Carrinho que deve chegar ao command block da pista no tick indicado."""

    tick: int
    lane: int
    riders: tuple[Rider, ...]  # empilhados do grave (embaixo) ao agudo


def lane_of(midi_pitch: int) -> int:
    return midi_pitch % LANE_COUNT


def to_tick(seconds: float) -> int:
    return round(seconds * TICKS_PER_SECOND)


def fold_into_range(midi_pitch: int) -> tuple[int, int]:
    """Desloca por oitavas até a nota caber nas vozes. Retorna (nota, deslocamento)."""
    lowest, highest = VOICES[0].lowest_midi, VOICES[-1].highest_midi
    shift = 0
    while midi_pitch + shift < lowest:
        shift += SEMITONES_PER_OCTAVE
    while midi_pitch + shift > highest:
        shift -= SEMITONES_PER_OCTAVE
    return midi_pitch + shift, shift


def voice_for(midi_pitch: int) -> Voice:
    """Voz mais aguda cuja faixa já começa em ou abaixo da nota."""
    return [voice for voice in VOICES if voice.lowest_midi <= midi_pitch][-1]


def playsound_pitch(voice: Voice, midi_pitch: int) -> float:
    semitones = midi_pitch - voice.lowest_midi
    return round(PLAYSOUND_MIN_PITCH * 2 ** (semitones / SEMITONES_PER_OCTAVE), 6)


def make_rider(note: Note) -> Rider:
    midi_pitch, shift = fold_into_range(note.pitch)
    voice = voice_for(midi_pitch)
    return Rider(
        voice=voice,
        midi_pitch=midi_pitch,
        octave_shift=shift,
        playsound_pitch=playsound_pitch(voice, midi_pitch),
        volume=round(note.velocity / MAX_VELOCITY, 2),
    )


def build_carts(notes: list[Note]) -> list[Cart]:
    """Agrupa notas do mesmo tick e da mesma pista no mesmo carrinho (mobs empilhados)."""
    slots: dict[tuple[int, int], dict[int, Rider]] = defaultdict(dict)
    for note in notes:
        rider = make_rider(note)
        slot = slots[(to_tick(note.start), lane_of(note.pitch))]
        current = slot.get(rider.midi_pitch)
        if current is None or rider.volume > current.volume:  # notas idênticas: fica a mais forte
            slot[rider.midi_pitch] = rider

    return [
        Cart(tick, lane, tuple(slot[pitch] for pitch in sorted(slot)))
        for (tick, lane), slot in sorted(slots.items())
    ]


def load_carts(path: str, tracks: set[int] | None) -> tuple[int, list[Cart]]:
    notes, _, _ = parse_midi(path)
    selected = [note for note in notes if tracks is None or note.track in tracks]
    if not selected:
        raise MidiError("nenhuma nota nas trilhas selecionadas")
    return len(selected), build_carts(selected)
