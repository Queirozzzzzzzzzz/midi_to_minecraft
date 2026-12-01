"""Escrita idempotente de arquivos .mcfunction gerados."""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class WriteSummary:
    created: int = 0
    updated: int = 0
    skipped: int = 0
    removed: int = 0


def _write(path: Path, content: str, summary: WriteSummary) -> None:
    if path.exists():
        if path.read_text(encoding="utf-8") == content:
            summary.skipped += 1
            return
        summary.updated += 1
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        summary.created += 1
    path.write_text(content, encoding="utf-8")


def write_functions(root: Path, functions: dict[str, list[str]], managed_dirs: tuple[str, ...]) -> WriteSummary:
    """Grava as funções (nome -> comandos) e remove arquivos antigos das pastas gerenciadas."""
    summary = WriteSummary()
    expected = set()
    for name, commands in functions.items():
        path = root / f"{name}.mcfunction"
        expected.add(path)
        _write(path, "\n".join(commands) + "\n", summary)

    for directory in managed_dirs:
        for stale in sorted((root / directory).glob("*.mcfunction")):
            if stale not in expected:
                stale.unlink()
                summary.removed += 1
    return summary
