"""Leitor de arquivos MIDI (formatos 0 e 1), sem dependências externas."""

from __future__ import annotations

import struct
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple


NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
DEFAULT_TEMPO_US = 500_000  # 120 BPM, padrão do MIDI quando não há evento de tempo
UNTERMINATED_NOTE_SECONDS = 0.25

_META_EVENT = 0xFF
_SYSEX_EVENTS = (0xF0, 0xF7)
_NOTE_OFF, _NOTE_ON = 0x80, 0x90
_PROGRAM_CHANGE, _CHANNEL_PRESSURE = 0xC0, 0xD0
_META_TRACK_NAME = 0x03
_META_END_OF_TRACK = 0x2F
_META_TEMPO = 0x51
_META_TIME_SIGNATURE = 0x58


class MidiError(Exception):
    """Arquivo MIDI inválido ou não suportado."""


@dataclass
class Note:
    start: float  # segundos
    end: float
    pitch: int
    velocity: int
    channel: int
    track: int


@dataclass
class TrackInfo:
    index: int
    name: str = ""
    programs: set[int] = field(default_factory=set)


@dataclass
class MidiInfo:
    ppq: int
    bpms: list[float]
    time_sig: str | None
    tempo_changes: int


class _RawEvent(NamedTuple):
    tick: int
    track: int
    is_note_on: bool
    channel: int
    pitch: int
    velocity: int


@dataclass
class _TrackData:
    info: TrackInfo
    events: list[_RawEvent] = field(default_factory=list)
    tempos: list[tuple[int, int]] = field(default_factory=list)  # (tick, µs/semínima)
    time_signature: str | None = None


def note_name(pitch: int) -> str:
    return f"{NOTE_NAMES[pitch % 12]}{pitch // 12 - 1}"


class _Cursor:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self._pos = 0

    def at_end(self) -> bool:
        return self._pos >= len(self._data)

    def peek(self) -> int:
        self._ensure(1)
        return self._data[self._pos]

    def byte(self) -> int:
        self._ensure(1)
        value = self._data[self._pos]
        self._pos += 1
        return value

    def read(self, size: int) -> bytes:
        self._ensure(size)
        chunk = self._data[self._pos:self._pos + size]
        self._pos += size
        return chunk

    def variable_length(self) -> int:
        value = 0
        while True:
            current = self.byte()
            value = (value << 7) | (current & 0x7F)
            if not current & 0x80:
                return value

    def _ensure(self, size: int) -> None:
        if self._pos + size > len(self._data):
            raise MidiError("arquivo MIDI truncado")


class _TempoMap:
    """Converte ticks MIDI em segundos respeitando mudanças de tempo."""

    def __init__(self, tempo_events: list[tuple[int, int]], ppq: int) -> None:
        events = sorted(tempo_events)
        if not events or events[0][0] > 0:
            events.insert(0, (0, DEFAULT_TEMPO_US))
        self._ppq = ppq
        self._ticks: list[int] = []
        self._elapsed: list[float] = []
        self._tempos: list[int] = []
        self._build(events)

    @property
    def bpms(self) -> list[float]:
        return sorted({round(60e6 / tempo, 1) for tempo in self._tempos})

    def seconds(self, tick: int) -> float:
        index = bisect_right(self._ticks, tick) - 1
        return self._elapsed[index] + self._span(tick - self._ticks[index], self._tempos[index])

    def _build(self, events: list[tuple[int, int]]) -> None:
        elapsed, prev_tick, prev_tempo = 0.0, 0, events[0][1]
        for tick, tempo in events:
            elapsed += self._span(tick - prev_tick, prev_tempo)
            self._ticks.append(tick)
            self._elapsed.append(elapsed)
            self._tempos.append(tempo)
            prev_tick, prev_tempo = tick, tempo

    def _span(self, ticks: int, tempo_us: int) -> float:
        return ticks * tempo_us / 1e6 / self._ppq


def _split_chunks(data: bytes) -> tuple[int, list[bytes]]:
    if data[:4] != b"MThd":
        raise MidiError("não é um arquivo MIDI válido")
    header_length = struct.unpack(">I", data[4:8])[0]
    _format, track_count, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise MidiError("divisão de tempo SMPTE não suportada")

    position, chunks = 8 + header_length, []
    for _ in range(track_count):
        if data[position:position + 4] != b"MTrk":
            break
        length = struct.unpack(">I", data[position + 4:position + 8])[0]
        chunks.append(data[position + 8:position + 8 + length])
        position += 8 + length
    return division, chunks


def _read_meta_event(cursor: _Cursor, tick: int, track: _TrackData) -> bool:
    """Lê um meta evento. Retorna True quando é o fim da trilha."""
    cursor.byte()  # 0xFF
    meta_type = cursor.byte()
    payload = cursor.read(cursor.variable_length())

    if meta_type == _META_TEMPO and len(payload) == 3:
        track.tempos.append((tick, int.from_bytes(payload, "big")))
    elif meta_type == _META_TRACK_NAME and not track.info.name:
        track.info.name = payload.decode("latin-1", "replace")
    elif meta_type == _META_TIME_SIGNATURE and track.time_signature is None and len(payload) >= 2:
        track.time_signature = f"{payload[0]}/{2 ** payload[1]}"
    return meta_type == _META_END_OF_TRACK


def _skip_sysex(cursor: _Cursor) -> None:
    cursor.byte()
    cursor.read(cursor.variable_length())


def _read_channel_event(cursor: _Cursor, status: int, tick: int, track: _TrackData) -> None:
    kind, channel = status & 0xF0, status & 0x0F

    if kind in (_PROGRAM_CHANGE, _CHANNEL_PRESSURE):
        value = cursor.byte()
        if kind == _PROGRAM_CHANGE:
            track.info.programs.add(value)
        return

    pitch, velocity = cursor.byte(), cursor.byte()
    if kind == _NOTE_ON and velocity > 0:
        track.events.append(_RawEvent(tick, track.info.index, True, channel, pitch, velocity))
    elif kind in (_NOTE_ON, _NOTE_OFF):  # note-on com velocity 0 equivale a note-off
        track.events.append(_RawEvent(tick, track.info.index, False, channel, pitch, 0))


def _parse_track(index: int, data: bytes) -> _TrackData:
    cursor = _Cursor(data)
    track = _TrackData(TrackInfo(index))
    tick, status = 0, 0

    while not cursor.at_end():
        tick += cursor.variable_length()
        first = cursor.peek()
        if first == _META_EVENT:
            if _read_meta_event(cursor, tick, track):
                break
        elif first in _SYSEX_EVENTS:
            _skip_sysex(cursor)
        else:
            if first & 0x80:  # sem bit alto = running status
                status = cursor.byte()
            _read_channel_event(cursor, status, tick, track)
    return track


def _pair_notes(events: list[_RawEvent], tempo_map: _TempoMap) -> list[Note]:
    pending: dict[tuple[int, int, int], list[tuple[int, int]]] = defaultdict(list)
    notes: list[Note] = []

    for event in sorted(events, key=lambda e: (e.tick, e.is_note_on)):  # note-off antes de note-on
        key = (event.track, event.channel, event.pitch)
        if event.is_note_on:
            pending[key].append((event.tick, event.velocity))
        elif pending[key]:
            start_tick, velocity = pending[key].pop(0)
            notes.append(Note(tempo_map.seconds(start_tick), tempo_map.seconds(event.tick),
                              event.pitch, velocity, event.channel, event.track))

    for (track, channel, pitch), starts in pending.items():
        for start_tick, velocity in starts:  # notas sem note-off
            start = tempo_map.seconds(start_tick)
            notes.append(Note(start, start + UNTERMINATED_NOTE_SECONDS, pitch, velocity, channel, track))

    notes.sort(key=lambda n: (n.start, n.pitch))
    return notes


def parse_midi(path: str | Path) -> tuple[list[Note], list[TrackInfo], MidiInfo]:
    """Lê o arquivo e retorna (notas em segundos, trilhas, informações gerais)."""
    ppq, chunks = _split_chunks(Path(path).read_bytes())
    tracks = [_parse_track(index, chunk) for index, chunk in enumerate(chunks)]

    tempo_events = [tempo for track in tracks for tempo in track.tempos]
    tempo_map = _TempoMap(tempo_events, ppq)
    raw_events = [event for track in tracks for event in track.events]

    info = MidiInfo(
        ppq=ppq,
        bpms=tempo_map.bpms,
        time_sig=next((t.time_signature for t in tracks if t.time_signature), None),
        tempo_changes=len(tempo_events),
    )
    return _pair_notes(raw_events, tempo_map), [t.info for t in tracks], info
