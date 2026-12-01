"""Processamento de áudio: estimar a nota de um som, afiná-lo e encurtá-lo."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile


MIN_F0_HZ = 60.0
MAX_F0_HZ = 1500.0
ANALYSIS_WINDOW_S = 0.12
ONSET_THRESHOLD = 0.05  # fração do pico que marca o início do som
FADE_IN_S = 0.003
FADE_OUT_FRACTION = 0.4
PEAK_LEVEL = 0.9
PEAK_TOLERANCE = 0.85  # pico mais curto aceito em relação ao maior
A4_MIDI, A4_HZ = 69, 440.0


@dataclass(frozen=True)
class PitchEstimate:
    frequency: float  # Hz
    clarity: float  # 0 a 1; abaixo de ~0.3 o som é ruidoso e a estimativa é incerta


def hz_from_midi(midi: float) -> float:
    return A4_HZ * 2 ** ((midi - A4_MIDI) / 12)


def read_mono(path: Path) -> tuple[np.ndarray, int]:
    data, sample_rate = soundfile.read(path, always_2d=True)
    return data.mean(axis=1), sample_rate


def write_ogg(path: Path, signal: np.ndarray, sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    soundfile.write(path, signal, sample_rate, format="OGG", subtype="VORBIS")


def trim_onset(signal: np.ndarray) -> np.ndarray:
    """Remove o silêncio inicial."""
    above = np.flatnonzero(np.abs(signal) >= ONSET_THRESHOLD * np.max(np.abs(signal)))
    return signal[above[0]:] if above.size else signal


def _loudest_window(signal: np.ndarray, size: int) -> np.ndarray:
    if len(signal) <= size:
        return signal
    energy = np.cumsum(np.concatenate(([0.0], signal ** 2)))
    window_energy = energy[size:] - energy[:-size]
    start = int(np.argmax(window_energy))
    return signal[start:start + size]


def estimate_pitch(signal: np.ndarray, sample_rate: int) -> PitchEstimate:
    """Estima a frequência fundamental por autocorrelação no trecho mais forte."""
    segment = _loudest_window(signal, int(ANALYSIS_WINDOW_S * sample_rate))
    segment = (segment - segment.mean()) * np.hanning(len(segment))
    spectrum = np.fft.rfft(segment, n=2 * len(segment))
    autocorrelation = np.fft.irfft(np.abs(spectrum) ** 2)[:len(segment)]
    autocorrelation /= autocorrelation[0] or 1.0

    min_lag = int(sample_rate / MAX_F0_HZ)
    max_lag = min(int(sample_rate / MIN_F0_HZ), len(segment) - 1)
    lag = _first_strong_peak(autocorrelation, min_lag, max_lag)
    return PitchEstimate(sample_rate / _refine_peak(autocorrelation, lag), float(autocorrelation[lag]))


def _first_strong_peak(autocorrelation: np.ndarray, min_lag: int, max_lag: int) -> int:
    """Menor lag cujo pico chega perto do máximo (evita escolher uma oitava abaixo)."""
    region = autocorrelation[min_lag:max_lag]
    threshold = PEAK_TOLERANCE * region.max()
    is_peak = (region[1:-1] >= region[:-2]) & (region[1:-1] > region[2:]) & (region[1:-1] >= threshold)
    candidates = np.flatnonzero(is_peak)
    return min_lag + 1 + int(candidates[0]) if candidates.size else min_lag + int(np.argmax(region))


def _refine_peak(values: np.ndarray, index: int) -> float:
    """Interpolação parabólica em torno do pico."""
    if index <= 0 or index >= len(values) - 1:
        return float(index)
    left, center, right = values[index - 1], values[index], values[index + 1]
    denominator = left - 2 * center + right
    return index + (0.5 * (left - right) / denominator if denominator else 0.0)


def resample(signal: np.ndarray, pitch_ratio: float) -> np.ndarray:
    """Muda o tom (e a duração) por reamostragem: ratio 2.0 = uma oitava acima."""
    new_length = max(1, int(len(signal) / pitch_ratio))
    positions = np.linspace(0, len(signal) - 1, new_length)
    return np.interp(positions, np.arange(len(signal)), signal)


def shape_envelope(signal: np.ndarray, sample_rate: int, length_s: float) -> np.ndarray:
    """Corta no comprimento pedido com fade-in curto e fade-out suave, e normaliza o volume."""
    shaped = signal[:int(length_s * sample_rate)].copy()
    fade_in = min(len(shaped), int(FADE_IN_S * sample_rate))
    fade_out = int(len(shaped) * FADE_OUT_FRACTION)
    if fade_in:
        shaped[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    if fade_out:
        shaped[-fade_out:] *= np.cos(np.linspace(0.0, np.pi / 2, fade_out)) ** 2
    peak = np.max(np.abs(shaped))
    return shaped * (PEAK_LEVEL / peak) if peak else shaped


def make_note_sample(signal: np.ndarray, sample_rate: int, source_hz: float,
                     target_midi: float, length_s: float) -> np.ndarray:
    """Amostra curta cujo tom, tocado com pitch 1.0, é a nota target_midi."""
    ratio = hz_from_midi(target_midi) / source_hz
    return shape_envelope(resample(trim_onset(signal), ratio), sample_rate, length_s)
