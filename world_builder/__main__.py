import importlib
import sys

COMMANDS = {
    "analyze": "world_builder.cli.analyze_midi",
    "plan": "world_builder.cli.plan_mapping",
    "setup-pack": "world_builder.cli.setup_pack",
    "build-map": "world_builder.cli.build_map",
    "build-datapack": "world_builder.cli.build_datapack",
    "build-sounds": "world_builder.cli.build_sound_pack",
}


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else None
    if command not in COMMANDS:
        sys.exit(f"Uso: python -m world_builder <{'|'.join(COMMANDS)}> [argumentos]")
    sys.argv = [f"world_builder {command}", *sys.argv[2:]]
    importlib.import_module(COMMANDS[command]).main()


if __name__ == "__main__":
    main()
