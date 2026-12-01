"""Cria o resource pack com os sons dos animais, afinados e curtos."""

import argparse
import json
import sys
import zipfile
from pathlib import Path

from world_builder.cli.common import GAME_VERSION, NAMESPACE, minecraft_dir
from world_builder.minecraft.assets import AssetError, AssetIndex
from world_builder.settings import SEMITONES_PER_OCTAVE, VOICES, Voice


try:
    from world_builder.audio.tools import estimate_pitch, make_note_sample, read_mono, write_ogg
except ImportError:
    sys.exit("ERRO: faltam bibliotecas. Rode: pip install numpy soundfile")


RESOURCE_PACK_NAME = "midinotes_sounds"
DEFAULT_LENGTH_MS = 350  # duração do som tocado com pitch 1.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--version", default=GAME_VERSION, help="versão instalada do jogo")
    parser.add_argument("--length-ms", type=float, default=DEFAULT_LENGTH_MS, help="duração de cada nota (ms)")
    parser.add_argument("--f0", action="append", default=[], metavar="ANIMAL=HZ",
                        help="força a frequência do som de um animal (pode repetir)")
    parser.add_argument("--format", type=int, help="pack format do resource pack (padrão: lido do jogo)")
    parser.add_argument("--out", help=f"pasta de saída (padrão: resourcepacks/{RESOURCE_PACK_NAME})")
    return parser.parse_args()


def parse_overrides(items: list[str]) -> dict[str, float]:
    overrides = {}
    for item in items:
        name, _, value = item.partition("=")
        if not value:
            sys.exit(f"ERRO: --f0 deve ser ANIMAL=HZ, recebido: {item}")
        overrides[name.strip()] = float(value)
    return overrides


def detect_resource_format(root: Path, version: str) -> int | None:
    jar = root / "versions" / version / f"{version}.jar"
    if not jar.is_file():
        return None
    try:
        with zipfile.ZipFile(jar) as archive:
            pack_version = json.loads(archive.read("version.json")).get("pack_version", {})
        value = pack_version.get("resource_major", pack_version.get("resource"))
        return int(value) if value is not None else None
    except (KeyError, ValueError, zipfile.BadZipFile):
        return None


def animal_of(voice: Voice) -> str:
    return voice.mob.split(":")[1]


def event_of(voice: Voice) -> str:
    return voice.sound.split(":")[1]


def build_voice_sample(voice: Voice, index: AssetIndex, length_s: float, overrides: dict[str, float]):
    animal = animal_of(voice)
    key = index.find_sample(animal)
    signal, sample_rate = read_mono(index.path_of(key))
    estimate = estimate_pitch(signal, sample_rate)
    frequency = overrides.get(animal, estimate.frequency)
    target_midi = voice.lowest_midi + SEMITONES_PER_OCTAVE  # nota tocada com pitch 1.0
    sample = make_note_sample(signal, sample_rate, frequency, target_midi, length_s)
    print(f"  {animal:<8} {key.rsplit('/', 1)[-1]:<10} nota detectada {frequency:7.1f} Hz "
          f"(clareza {estimate.clarity:.2f}){' [manual]' if animal in overrides else ''}")
    return sample, sample_rate


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main() -> None:
    args = parse_args()
    root = minecraft_dir()
    out = Path(args.out) if args.out else root / "resourcepacks" / RESOURCE_PACK_NAME
    pack_format = args.format or detect_resource_format(root, args.version)
    if pack_format is None:
        sys.exit("ERRO: não consegui ler o pack format do jogo. Informe com --format NÚMERO.")

    try:
        index = AssetIndex(root, args.version)
        overrides = parse_overrides(args.f0)
        sounds = {}
        print("Amostras (cada uma tocada com pitch 1.0 = nota de referência da voz):")
        for voice in VOICES:
            sample, sample_rate = build_voice_sample(voice, index, args.length_ms / 1000, overrides)
            write_ogg(out / "assets" / NAMESPACE / "sounds" / f"{event_of(voice)}.ogg", sample, sample_rate)
            sounds[event_of(voice)] = {"sounds": [{"name": f"{NAMESPACE}:{event_of(voice)}"}]}
    except (AssetError, OSError) as error:
        sys.exit(f"ERRO: {error}")

    write_text(out / "assets" / NAMESPACE / "sounds.json", json.dumps(sounds, indent=2) + "\n")
    meta = {"pack": {"description": "Sons dos animais para midinotes", "min_format": pack_format, "max_format": pack_format}}
    write_text(out / "pack.mcmeta", json.dumps(meta, indent=2) + "\n")

    print(f"\nPack gerado em: {out} (format {pack_format})")
    print("No jogo: Opções > Pacotes de recursos > ative 'midinotes_sounds'.")
    print("Depois rode: python -m world_builder build-datapack <midi> e /reload")


if __name__ == "__main__":
    main()
