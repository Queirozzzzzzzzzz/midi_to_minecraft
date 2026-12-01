"""Resume trilhas, faixa de notas e polifonia de um arquivo MIDI."""

import argparse
import sys
from collections import Counter, defaultdict

from world_builder.midi.reader import note_name, parse_midi
from world_builder.settings import TICKS_PER_SECOND


TPS = TICKS_PER_SECOND


def max_simultaneous(notes, tick_grid=False):
    """Máximo de notas tocando ao mesmo tempo (ou iniciando no mesmo tick MC)."""
    if tick_grid:
        c = Counter(round(n.start * TPS) for n in notes)
        return max(c.values()) if c else 0
    ev = []
    for n in notes:
        ev.append((n.start, 1))
        ev.append((n.end, -1))
    ev.sort(key=lambda e: (round(e[0], 4), e[1]))
    cur = best = 0
    for _, d in ev:
        cur += d
        best = max(best, cur)
    return best


def report(path, sel, transpose, show_lanes):
    notes, tracks, info = parse_midi(path)
    if not notes:
        sys.exit("ERRO: nenhuma nota encontrada.")
    dur = max(n.end for n in notes)
    print(f"Arquivo: {path}")
    print(f"Duração: {dur:.1f}s ({int(dur // 60)}:{int(dur % 60):02d}) | PPQ {info.ppq} | "
          f"BPM: {', '.join(map(str, info.bpms[:6]))}"
          f"{' ...' if len(info.bpms) > 6 else ''} | compasso {info.time_sig or '?'} | "
          f"mudanças de tempo: {info.tempo_changes}")
    print(f"Total de notas: {len(notes)}\n")

    print("Trilhas:")
    print(f"{'#':>2} {'nome':<24} {'canais':<8} {'prog':<10} {'notas':>6} {'faixa':<12} {'simult.':>7} {'dist.':>5}")
    by_track = defaultdict(list)
    for n in notes:
        by_track[n.track].append(n)
    for t in tracks:
        tn = by_track.get(t.index, [])
        if not tn:
            continue
        lo, hi = min(n.pitch for n in tn), max(n.pitch for n in tn)
        drum = " (percussão?)" if 9 in {n.channel for n in tn} else ""
        print(f"{t.index:>2} {t.name[:24]:<24} {','.join(map(str, sorted({n.channel for n in tn}))):<8} "
              f"{','.join(map(str, sorted(t.programs))) or '-':<10} {len(tn):>6} "
              f"{note_name(lo)}-{note_name(hi):<8} {max_simultaneous(tn):>7} "
              f"{len({n.pitch for n in tn}):>5}{drum}")

    chosen = [n for n in notes if sel is None or n.track in sel]
    if sel is not None:
        for n in chosen:
            n.pitch += transpose
    elif transpose:
        for n in chosen:
            n.pitch += transpose
    if not chosen:
        sys.exit("ERRO: nenhuma nota nas trilhas selecionadas.")

    title = "Seleção" if sel is not None else "Todas as trilhas"
    lo, hi = min(n.pitch for n in chosen), max(n.pitch for n in chosen)
    pitches = Counter(n.pitch for n in chosen)
    quant = Counter(round(n.start * TPS) for n in chosen)
    # notas que colidem (mesmo pitch, mesmo tick) após quantizar
    dup = Counter((round(n.start * TPS), n.pitch) for n in chosen)
    lost = sum(v - 1 for v in dup.values() if v > 1)
    span = max(n.start for n in chosen) - min(n.start for n in chosen)
    peak = max(Counter(int(n.start) for n in chosen).values())

    print(f"\n{title}{' (tracks ' + ','.join(map(str, sorted(sel))) + ')' if sel else ''}"
          f"{f', transposição {transpose:+d}' if transpose else ''}:")
    print(f"  notas: {len(chosen)} | faixa: {note_name(lo)}-{note_name(hi)} ({hi - lo + 1} semitons)")
    print(f"  pitches distintos (= pistas necessárias, 1 por nota): {len(pitches)}")
    print(f"  máx. notas tocando juntas: {max_simultaneous(chosen)} | "
          f"máx. começando no mesmo tick: {max_simultaneous(chosen, True)}")
    print(f"  ticks MC com nota: {len(quant)} | duplicatas pós-quantização (20 tps): {lost}")
    print(f"  pico: {peak} notas/s | média: {len(chosen) / max(span, 1):.1f} notas/s")

    if show_lanes:
        print("\nUso por nota (pista sugerida = nota distinta):")
        for p in sorted(pitches):
            print(f"  {note_name(p):<4} (MIDI {p:>3}): {pitches[p]:>5}x")

    print("\nDica: playsound com pitch cobre 2 oitavas por som base (0.5-2.0).")
    print(f"Faixa atual = {(hi - lo) / 12:.1f} oitavas -> "
          f"{'cabe em 1 som base' if hi - lo <= 24 else 'precisa de 2+ sons/instrumentos base'}.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("midi")
    ap.add_argument("--tracks", help="índices separados por vírgula, ex: 1,2")
    ap.add_argument("--transpose", type=int, default=0, help="semitons (ex: -12)")
    ap.add_argument("--lanes", action="store_true", help="lista uso por nota")
    a = ap.parse_args()
    sel = {int(x) for x in a.tracks.split(",")} if a.tracks else None
    report(a.midi, sel, a.transpose, a.lanes)


if __name__ == "__main__":
    main()
