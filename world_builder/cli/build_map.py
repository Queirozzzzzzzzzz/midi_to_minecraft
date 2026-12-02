"""Gera as funções do datapack que constroem o mapa de pistas e command blocks."""

import argparse
from pathlib import Path

from world_builder.cli.common import (
    add_layout_arguments,
    function_dir,
    layout_from_args,
    resolve_world,
)
from world_builder.minecraft.map_commands import (
    all_commands,
    autostart_commands,
    build_commands,
    build_structure_commands,
    camera_commands,
    camera_go_commands,
    camera_reset_commands,
    camera_save_commands,
    clear_commands,
    resume_commands,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    add_layout_arguments(parser)
    return parser.parse_args()


def write_function(directory: Path, name: str, commands: list[str]) -> None:
    path = directory / f"{name}.mcfunction"
    content = "\n".join(commands) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == content:
        print(f"[skip]    {name}.mcfunction")
        return
    status = "update" if path.exists() else "create"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"[{status:<6}] {name}.mcfunction ({len(commands)} comandos)")


def main() -> None:
    args = parse_args()
    world = resolve_world(args)
    layout = layout_from_args(args)
    functions = {
        "build": build_commands(layout),
        "build_structure": build_structure_commands(layout),
        "clear": clear_commands(layout),
        "camera": camera_commands(layout),
        "camera_go": camera_go_commands(),
        "camera_save": camera_save_commands(),
        "camera_reset": camera_reset_commands(),
        "all": all_commands(),
        "resume": resume_commands(),
        "autostart": autostart_commands(layout),
    }

    directory = function_dir(world)
    for name, commands in functions.items():
        write_function(directory, name, commands)

    print(f"\nTempo de viagem (spawn -> command block): {layout.lead_ticks} ticks")
    print("No jogo: /reload, /function notes:build (aguarde 'mapa construído') e /function notes:camera")


if __name__ == "__main__":
    main()
