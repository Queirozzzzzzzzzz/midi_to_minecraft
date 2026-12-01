"""Caminhos, constantes e argumentos compartilhados pelos comandos."""

import argparse
import os
import sys
from pathlib import Path

from world_builder.minecraft.layout import Layout


WORLD_NAME = "tiktok_test"
PACK_NAME = "midinotes"
NAMESPACE = "notes"
GAME_VERSION = "26.3"


def minecraft_dir() -> Path:
    if sys.platform.startswith("win"):
        return Path(os.environ["APPDATA"]) / ".minecraft"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/minecraft"
    return Path.home() / ".minecraft"


def add_layout_arguments(parser: argparse.ArgumentParser) -> None:
    """Argumentos de mundo e geometria compartilhados pelos comandos."""
    defaults = Layout()
    parser.add_argument("--world", help=f"pasta do mundo (padrão: saves/{WORLD_NAME})")
    parser.add_argument("--origin", type=int, nargs=3, metavar=("X", "Y", "Z"),
                        default=(defaults.origin_x, defaults.origin_y, defaults.origin_z),
                        help="posição do trilho na linha dos command blocks (pista C)")
    parser.add_argument("--spacing", type=int, default=defaults.lane_spacing, help="blocos entre pistas")
    parser.add_argument("--runway", type=int, default=defaults.runway_length,
                        help="distância do spawn até os portões")
    parser.add_argument("--extension", type=int, default=defaults.visual_extension,
                        help="trilho extra só visual, além do spawn e do fim")
    parser.add_argument("--camera-fov", type=float, default=defaults.camera_fov,
                        help="FOV horizontal usado para enquadrar as pistas (graus)")


def layout_from_args(args: argparse.Namespace) -> Layout:
    return Layout(
        *args.origin,
        lane_spacing=args.spacing,
        runway_length=args.runway,
        visual_extension=args.extension,
        camera_fov=args.camera_fov,
    )


def resolve_world(args: argparse.Namespace) -> Path:
    world = Path(args.world) if args.world else minecraft_dir() / "saves" / WORLD_NAME
    if not (world / "level.dat").is_file():
        sys.exit(f"ERRO: mundo não encontrado (level.dat ausente): {world}")
    return world


def function_dir(world: Path) -> Path:
    pack = world / "datapacks" / PACK_NAME
    if not (pack / "pack.mcmeta").is_file():
        sys.exit(f"ERRO: datapack '{PACK_NAME}' não encontrado em {world}. Rode 'python -m world_builder setup-pack' primeiro.")
    return pack / "data" / NAMESPACE / "function"
