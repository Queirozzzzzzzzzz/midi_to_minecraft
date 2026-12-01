"""Acesso aos sons originais do Minecraft (pasta assets do launcher)."""

import json
import re
from pathlib import Path


class AssetError(Exception):
    """Falha ao localizar os arquivos de som do jogo."""


class AssetIndex:
    def __init__(self, minecraft_dir: Path, game_version: str) -> None:
        self._objects_dir = minecraft_dir / "assets" / "objects"
        self._objects = self._load_objects(minecraft_dir, game_version)

    def find_sample(self, animal: str) -> str:
        """Chave do som 'say' do animal (ex.: minecraft/sounds/mob/pig/say1.ogg)."""
        say = re.compile(rf"^minecraft/sounds/.*/{animal}/[^/]*say[^/]*\.ogg$")
        any_sound = re.compile(rf"^minecraft/sounds/.*/{animal}/[^/]*\.ogg$")
        for pattern in (say, any_sound):
            matches = sorted(key for key in self._objects if pattern.match(key))
            if matches:
                return matches[0]
        raise AssetError(f"nenhum som encontrado para '{animal}' nos assets do jogo")

    def path_of(self, key: str) -> Path:
        digest = self._objects[key]["hash"]
        return self._objects_dir / digest[:2] / digest

    def _load_objects(self, minecraft_dir: Path, game_version: str) -> dict:
        index_file = self._index_file(minecraft_dir, game_version)
        return json.loads(index_file.read_text(encoding="utf-8"))["objects"]

    @staticmethod
    def _index_file(minecraft_dir: Path, game_version: str) -> Path:
        indexes = minecraft_dir / "assets" / "indexes"
        version_json = minecraft_dir / "versions" / game_version / f"{game_version}.json"
        if version_json.is_file():
            index_id = json.loads(version_json.read_text(encoding="utf-8")).get("assetIndex", {}).get("id")
            if index_id and (indexes / f"{index_id}.json").is_file():
                return indexes / f"{index_id}.json"
        candidates = sorted(indexes.glob("*.json"), key=lambda path: path.stat().st_mtime)
        if not candidates:
            raise AssetError(f"índice de assets não encontrado em {indexes}")
        return candidates[-1]
