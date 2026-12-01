"""Gera o datapack que cria os carrinhos e toca as notas de um arquivo MIDI."""

import argparse
import sys

from world_builder.cli.common import (
    add_layout_arguments,
    function_dir,
    layout_from_args,
    resolve_world,
)
from world_builder.midi.mapping import Cart, load_carts
from world_builder.midi.reader import MidiError
from world_builder.minecraft.cart_commands import (
    ENTITY_TAG,
    cleanup_commands,
    despawn_commands,
    despawn_delay_ticks,
    playsound_commands,
    register_spawn_commands,
    summon_command,
    team_setup_commands,
    where_commands,
)
from world_builder.minecraft.function_writer import WriteSummary, write_functions
from world_builder.minecraft.layout import Layout
from world_builder.minecraft.schedule import ScheduledCart, build_schedule, group_by_tick
from world_builder.settings import TICKS_PER_SECOND


MANAGED_DIRS = ("spawn", "play", "despawn")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("midi")
    parser.add_argument("--tracks", help="índices de trilhas separados por vírgula (padrão: todas)")
    parser.add_argument("--seconds", type=float, help="gera só os primeiros N segundos da música")
    add_layout_arguments(parser)
    return parser.parse_args()


def limit_seconds(carts: list[Cart], seconds: float | None) -> list[Cart]:
    if seconds is None:
        return carts
    return [cart for cart in carts if cart.tick <= seconds * TICKS_PER_SECOND]


def spawn_functions(by_tick: dict[int, list[ScheduledCart]], layout: Layout) -> dict[str, list[str]]:
    return {
        f"spawn/{tick}": [*(summon_command(item, layout) for item in items), *register_spawn_commands(tick)]
        for tick, items in by_tick.items()
    }


def play_functions(by_tick: dict[int, list[ScheduledCart]], layout: Layout) -> dict[str, list[str]]:
    return {
        f"play/{tick}": [line for item in items for line in playsound_commands(item, layout)]
        for tick, items in by_tick.items()
    }


def despawn_functions(spawn_ticks: list[int], layout: Layout) -> dict[str, list[str]]:
    delay = despawn_delay_ticks(layout)
    return {f"despawn/{tick + delay}": despawn_commands(tick) for tick in spawn_ticks}


def control_functions(spawn_ticks: list[int], play_ticks: list[int], layout: Layout) -> dict[str, list[str]]:
    delay = despawn_delay_ticks(layout)
    despawn_ticks = [tick + delay for tick in spawn_ticks]

    stop = [f"kill @e[tag={ENTITY_TAG}]"]
    stop += [f"schedule clear notes:spawn/{tick}" for tick in spawn_ticks]
    stop += [f"schedule clear notes:play/{tick}" for tick in play_ticks]
    stop += [f"schedule clear notes:despawn/{tick}" for tick in despawn_ticks]

    start = ["function notes:stop", *team_setup_commands()]
    start += [f"schedule function notes:spawn/{tick} {tick}t" for tick in spawn_ticks]
    start += [f"schedule function notes:play/{tick} {tick}t" for tick in play_ticks]
    start += [f"schedule function notes:despawn/{tick} {tick}t" for tick in despawn_ticks]
    start.append('tellraw @a {"text":"[midinotes] música iniciada","color":"green"}')

    return {
        "start": start,
        "stop": stop,
        "tick": cleanup_commands(layout),
        "where": where_commands(),
    }


def build_functions(carts: list[Cart], layout: Layout) -> tuple[dict[str, list[str]], list[ScheduledCart]]:
    schedule = build_schedule(carts, layout)
    spawns = group_by_tick(schedule, "spawn_tick")
    plays = group_by_tick(schedule, "sound_tick")
    functions = spawn_functions(spawns, layout)
    functions.update(play_functions(plays, layout))
    functions.update(despawn_functions(list(spawns), layout))
    functions.update(control_functions(list(spawns), list(plays), layout))
    return functions, schedule


def print_summary(functions: dict[str, list[str]], schedule: list[ScheduledCart], summary: WriteSummary) -> None:
    first, last = schedule[0].sound_tick, schedule[-1].sound_tick
    print(f"Carrinhos: {len(schedule)} | funções: {len(functions)}")
    print(f"Primeiro som: {first / TICKS_PER_SECOND:.1f}s após /function notes:start | último: {last / TICKS_PER_SECOND:.1f}s")
    print(f"Arquivos: {summary.created} criados, {summary.updated} atualizados, "
          f"{summary.skipped} iguais, {summary.removed} removidos")
    print("\nNo jogo: /reload, depois /function notes:start")


def main() -> None:
    args = parse_args()
    tracks = {int(i) for i in args.tracks.split(",")} if args.tracks else None
    world = resolve_world(args)
    layout = layout_from_args(args)

    try:
        _, carts = load_carts(args.midi, tracks)
    except (MidiError, OSError) as error:
        sys.exit(f"ERRO: {error}")
    carts = limit_seconds(carts, args.seconds)
    if not carts:
        sys.exit("ERRO: nenhum carrinho no intervalo pedido.")

    functions, schedule = build_functions(carts, layout)
    summary = write_functions(function_dir(world), functions, MANAGED_DIRS)
    print_summary(functions, schedule, summary)


if __name__ == "__main__":
    main()
