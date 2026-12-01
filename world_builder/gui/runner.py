"""Executa os comandos do world_builder dentro do app, capturando a saída de texto."""
import importlib
import io
import sys
import traceback
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout

from world_builder.__main__ import COMMANDS

Emit = Callable[[str], None]


class _EmitWriter(io.TextIOBase):
    def __init__(self, emit: Emit) -> None:
        self._emit = emit

    def write(self, text: str) -> int:
        if text:
            self._emit(text)
        return len(text)


def _exit_succeeded(code: object, emit: Emit) -> bool:
    if code is None or code == 0:
        return True
    if isinstance(code, str):
        emit(f"{code}\n")
    return False


def run_command(command: str, argv: list[str], emit: Emit) -> bool:
    """Roda um comando como se fosse chamado no terminal. Retorna True se terminou sem erro."""
    previous_argv = sys.argv
    sys.argv = [f"world_builder {command}", *argv]
    try:
        with redirect_stdout(_EmitWriter(emit)), redirect_stderr(_EmitWriter(emit)):
            importlib.import_module(COMMANDS[command]).main()
    except SystemExit as stop:
        return _exit_succeeded(stop.code, emit)
    except Exception:
        emit(traceback.format_exc())
        return False
    finally:
        sys.argv = previous_argv
    return True
