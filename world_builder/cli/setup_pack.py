"""Cria o datapack base no mundo do Minecraft."""

import argparse
import json
import sys
import zipfile
from pathlib import Path

from world_builder.cli.common import GAME_VERSION, NAMESPACE, PACK_NAME, minecraft_dir


DEFAULT_FORMAT = 121  # data pack format do 26.3 (fallback)


def detect_format(root: Path) -> int | None:
    """Lê o data pack format do version.json dentro do jar da versão instalada."""
    jar = root / "versions" / GAME_VERSION / f"{GAME_VERSION}.jar"
    if not jar.is_file():
        return None
    try:
        with zipfile.ZipFile(jar) as z:
            info = json.loads(z.read("version.json"))
        pv = info.get("pack_version", {})
        for key in ("data_major", "data"):
            if key in pv:
                return int(pv[key])
    except Exception:
        pass
    return None


def write(path: Path, content: str, root: Path) -> None:
    rel = path.relative_to(root)
    if path.exists():
        if path.read_text(encoding="utf-8") == content:
            print(f"[skip]    {rel}")
            return
        path.write_text(content, encoding="utf-8")
        print(f"[update]  {rel}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"[create]  {rel}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", help="pasta do mundo (padrão: saves/tiktok_test)")
    ap.add_argument("--format", type=int, help="data pack format manual")
    args = ap.parse_args()

    root = minecraft_dir()
    world = Path(args.world) if args.world else root / "saves" / "tiktok_test"
    if not (world / "level.dat").is_file():
        sys.exit(f"ERRO: mundo não encontrado (level.dat ausente): {world}")

    fmt = args.format or detect_format(root) or DEFAULT_FORMAT
    src = "manual" if args.format else ("jar" if detect_format(root) else "fallback")
    print(f"Mundo: {world}\nData pack format: {fmt} ({src})\n")

    pack = world / "datapacks" / PACK_NAME

    mcmeta = {
        "pack": {
            "description": "MIDI notes - Minecraft musical",
            "min_format": fmt,
            "max_format": fmt,
        }
    }
    write(pack / "pack.mcmeta", json.dumps(mcmeta, indent=2) + "\n", pack)

    write(
        pack / "data/minecraft/tags/function/load.json",
        json.dumps(
            {"values": [f"{NAMESPACE}:load", {"id": f"{NAMESPACE}:resume", "required": False}]},
            indent=2,
        ) + "\n",
        pack,
    )
    write(
        pack / "data/minecraft/tags/function/tick.json",
        json.dumps({"values": [f"{NAMESPACE}:tick"]}, indent=2) + "\n",
        pack,
    )
    write(
        pack / f"data/{NAMESPACE}/function/load.mcfunction",
        'tellraw @a {"text":"[midinotes] datapack carregado","color":"green"}\n',
        pack,
    )
    write(pack / f"data/{NAMESPACE}/function/tick.mcfunction", "# preenchido pelo gerador MIDI\n", pack)

    print("\nPronto. No jogo (mundo aberto): /reload")
    print("Esperado no chat: '[midinotes] datapack carregado'")
    print("Confira com: /datapack list  (não deve aparecer aviso de incompatível)")


if __name__ == "__main__":
    main()
