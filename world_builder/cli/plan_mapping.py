"""Mostra como um arquivo MIDI vira carrinhos no mapa."""

import argparse
import sys
from collections import Counter, defaultdict

from world_builder.midi.mapping import Cart, load_carts
from world_builder.midi.reader import NOTE_NAMES, MidiError, note_name
from world_builder.settings import TICKS_PER_SECOND, VOICES


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("midi")
    parser.add_argument("--tracks", help="índices separados por vírgula (padrão: todas)")
    parser.add_argument("--preview", type=int, default=8, help="carrinhos exibidos no início")
    return parser.parse_args()


def min_gap_per_lane(carts: list[Cart]) -> int:
    ticks_by_lane: dict[int, list[int]] = defaultdict(list)
    for cart in carts:
        ticks_by_lane[cart.lane].append(cart.tick)
    gaps = [b - a for ticks in ticks_by_lane.values() for a, b in zip(ticks, ticks[1:])]
    return min(gaps) if gaps else 0


def format_cart(cart: Cart) -> str:
    riders = " + ".join(
        f"{r.voice.name}:{note_name(r.midi_pitch)}(p={r.playsound_pitch:.3f})" for r in cart.riders
    )
    return f"  t={cart.tick:>5} ({cart.tick / TICKS_PER_SECOND:6.2f}s) pista {NOTE_NAMES[cart.lane]:<2} -> {riders}"


def print_report(note_count: int, carts: list[Cart], preview: int) -> None:
    riders = [rider for cart in carts for rider in cart.riders]
    by_voice = Counter(rider.voice.name for rider in riders)
    by_lane = Counter(cart.lane for cart in carts)
    adjusted = sum(1 for rider in riders if rider.octave_shift)
    last_tick = carts[-1].tick

    print(f"Notas: {note_count} | carrinhos: {len(carts)} | mobs: {len(riders)}")
    print(f"Duração: {last_tick / TICKS_PER_SECOND:.1f}s ({last_tick} ticks)")
    print("Mobs por voz: " + ", ".join(f"{v.name}/{v.mob.split(':')[1]}={by_voice[v.name]}" for v in VOICES))
    print("Carrinhos por pista: " + " ".join(f"{NOTE_NAMES[i]}={by_lane[i]}" for i in range(len(NOTE_NAMES))))
    print(f"Máx. mobs empilhados num carrinho: {max(len(c.riders) for c in carts)}")
    print(f"Máx. carrinhos no mesmo tick: {max(Counter(c.tick for c in carts).values())}")
    print(f"Menor intervalo na mesma pista: {min_gap_per_lane(carts)} ticks")
    print(f"Notas com oitava ajustada (fora da faixa dos sons): {adjusted}")
    print(f"\nPrimeiros {preview} carrinhos:")
    for cart in carts[:preview]:
        print(format_cart(cart))


def main() -> None:
    args = parse_args()
    tracks = {int(i) for i in args.tracks.split(",")} if args.tracks else None
    try:
        note_count, carts = load_carts(args.midi, tracks)
    except (MidiError, OSError) as error:
        sys.exit(f"ERRO: {error}")
    print_report(note_count, carts, args.preview)


if __name__ == "__main__":
    main()
