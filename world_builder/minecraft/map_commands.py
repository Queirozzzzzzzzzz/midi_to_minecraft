"""Gera os comandos (.mcfunction) que constroem, limpam e posicionam a câmera no mapa."""

from world_builder.midi.reader import NOTE_NAMES
from world_builder.minecraft.layout import MAX_FILL_BLOCKS, Layout
from world_builder.settings import LANE_COUNT


LANE_COLORS = (
    "red", "orange", "yellow", "lime", "green", "cyan",
    "light_blue", "blue", "purple", "magenta", "pink", "white",
)
RAIL = "minecraft:powered_rail[shape=north_south,powered=true]"
RAIL_BED = "minecraft:redstone_block"  # alimenta o powered rail
GATE_BLOCK = "minecraft:smooth_quartz"
GROUND_BLOCK = "minecraft:grass_block"
COMMAND_BLOCK = "minecraft:command_block"
STRUCTURE_FUNCTION = "notes:build_structure"
LOAD_CHECK_STEP = 16  # uma checagem por fileira de chunks
RETRY_TICKS = 10
CAMERA_STORAGE = "notes:camera"
STATE_OBJECTIVE = "notes.state"
RESUME_FLAG = "#resume"
AUTOSTART_RETRY_TICKS = 10
RUNNER_TAG = "notes_runner"


def _fill(start: tuple[int, int, int], end: tuple[int, int, int], block: str) -> str:
    return "fill {} {} {} {} {} {} {}".format(*start, *end, block)


def _setblock(pos: tuple[int, int, int], block: str) -> str:
    return "setblock {} {} {} {}".format(*pos, block)


def _split_by_depth(low: tuple[int, int, int], high: tuple[int, int, int]) -> list[tuple]:
    """Divide a área em fatias ao longo de Z para respeitar o limite do /fill."""
    cross_section = (high[0] - low[0] + 1) * (high[1] - low[1] + 1)
    slice_depth = max(1, MAX_FILL_BLOCKS // cross_section)
    return [
        ((low[0], low[1], z), (high[0], high[1], min(z + slice_depth - 1, high[2])))
        for z in range(low[2], high[2] + 1, slice_depth)
    ]


def _fill_area(low: tuple[int, int, int], high: tuple[int, int, int], block: str) -> list[str]:
    return [_fill(start, end, block) for start, end in _split_by_depth(low, high)]


def _forceload(layout: Layout, action: str) -> str:
    low, high = layout.build_bounds
    return f"forceload {action} {low[0]} {low[2]} {high[0]} {high[2]}"


def _clear_area(layout: Layout) -> list[str]:
    low, high = layout.build_bounds
    ground_low = (low[0], low[1] - 1, low[2])
    ground_high = (high[0], low[1] - 1, high[2])
    return _fill_area(low, high, "minecraft:air") + _fill_area(ground_low, ground_high, GROUND_BLOCK)


def clear_commands(layout: Layout) -> list[str]:
    return _clear_area(layout) + [_forceload(layout, "remove")]


def _lane_commands(layout: Layout, lane: int) -> list[str]:
    x, y = layout.lane_x(lane), layout.origin_y
    gate_y = y + layout.gate_height
    return [
        f"# pista {lane} ({NOTE_NAMES[lane]})",
        _fill((x, y - 1, layout.rail_z_min), (x, y - 1, layout.rail_z_max), RAIL_BED),
        _fill((x, y, layout.rail_z_min), (x, y, layout.rail_z_max), RAIL),
        _setblock((x, gate_y, layout.origin_z), COMMAND_BLOCK),
        _setblock((x, gate_y + 1, layout.origin_z), f"minecraft:{LANE_COLORS[lane]}_concrete"),
    ]


def _gate_commands(layout: Layout) -> list[str]:
    """Viga única sobre todas as pistas, apoiada em dois pilares nas pontas."""
    y, z = layout.origin_y, layout.origin_z
    gate_y = y + layout.gate_height
    left, right = layout.first_lane_x - 1, layout.last_lane_x + 1
    return [
        "# portão",
        _fill((left, gate_y, z), (right, gate_y, z), GATE_BLOCK),
        _fill((left, y, z), (left, gate_y - 1, z), GATE_BLOCK),
        _fill((right, y, z), (right, gate_y - 1, z), GATE_BLOCK),
    ]


def _loaded_checks(layout: Layout) -> list[str]:
    """Adia a construção enquanto algum chunk da área ainda não estiver carregado."""
    low, high = layout.build_bounds
    retry = f"schedule function {STRUCTURE_FUNCTION} {RETRY_TICKS}t"
    rows = sorted({*range(low[2], high[2] + 1, LOAD_CHECK_STEP), high[2]})
    return [
        f"execute unless loaded {x} {layout.origin_y} {z} run return run {retry}"
        for z in rows
        for x in (low[0], high[0])
    ]


def build_commands(layout: Layout) -> list[str]:
    """Carrega a área e agenda a construção."""
    return [
        _forceload(layout, "add"),
        'tellraw @a {"text":"[midinotes] carregando a área e construindo o mapa...","color":"yellow"}',
        f"schedule function {STRUCTURE_FUNCTION} 1t",
    ]


def build_structure_commands(layout: Layout) -> list[str]:
    commands = _loaded_checks(layout) + _clear_area(layout)
    commands += _gate_commands(layout)
    for lane in range(LANE_COUNT):
        commands += _lane_commands(layout, lane)
    commands.append('tellraw @a {"text":"[midinotes] mapa construído","color":"green"}')
    return commands


def camera_commands(layout: Layout) -> list[str]:
    """Vai para a câmera salva por camera_save; sem ela, para a posição padrão."""
    x, y, z = layout.camera_position
    tx, ty, tz = layout.camera_target
    return [
        f"execute if data storage {CAMERA_STORAGE} yaw run return run function notes:camera_go with storage {CAMERA_STORAGE}",
        f"tp @s {x:.2f} {y:.2f} {z:.2f} facing {tx:.2f} {ty:.2f} {tz:.2f}",
    ]


def camera_go_commands() -> list[str]:
    return ["$tp @s $(x) $(y) $(z) $(yaw) $(pitch)"]


def camera_save_commands() -> list[str]:
    """Guarda a posição e a direção do jogador como câmera."""
    store = f"execute store result storage {CAMERA_STORAGE}"
    return [
        f"{store} x double 0.001 run data get entity @s Pos[0] 1000",
        f"{store} y double 0.001 run data get entity @s Pos[1] 1000",
        f"{store} z double 0.001 run data get entity @s Pos[2] 1000",
        f"{store} yaw float 0.001 run data get entity @s Rotation[0] 1000",
        f"{store} pitch float 0.001 run data get entity @s Rotation[1] 1000",
        'tellraw @s [{"text":"[midinotes] câmera salva: ","color":"green"},'
        f'{{"nbt":"x","storage":"{CAMERA_STORAGE}"}},{{"text":" "}},'
        f'{{"nbt":"y","storage":"{CAMERA_STORAGE}"}},{{"text":" "}},'
        f'{{"nbt":"z","storage":"{CAMERA_STORAGE}"}}]',
    ]


def camera_reset_commands() -> list[str]:
    return [
        f"data modify storage {CAMERA_STORAGE} set value {{}}",
        'tellraw @s {"text":"[midinotes] câmera padrão restaurada","color":"yellow"}',
    ]


def all_commands() -> list[str]:
    """Para tudo, apaga o mapa e recarrega; o resume continua depois do reload."""
    return [
        "function notes:stop",
        "function notes:clear",
        f"scoreboard objectives add {STATE_OBJECTIVE} dummy",
        f"scoreboard players set {RESUME_FLAG} {STATE_OBJECTIVE} 1",
        f"tag @s add {RUNNER_TAG}",
        'tellraw @a {"text":"[midinotes] recarregando...","color":"yellow"}',
        "reload",
    ]


def resume_commands() -> list[str]:
    """Roda a cada reload; só age quando notes:all deixou o aviso."""
    return [
        f"scoreboard objectives add {STATE_OBJECTIVE} dummy",
        f"execute unless score {RESUME_FLAG} {STATE_OBJECTIVE} matches 1 run return 0",
        f"scoreboard players set {RESUME_FLAG} {STATE_OBJECTIVE} 0",
        "function notes:build",
        f"schedule function notes:autostart {AUTOSTART_RETRY_TICKS}t",
    ]


def autostart_commands(layout: Layout) -> list[str]:
    """Inicia a música quando o mapa está pronto (o último command block já existe)."""
    x, y, z = layout.lane_x(LANE_COUNT - 1), layout.origin_y + layout.gate_height, layout.origin_z
    retry = f"schedule function notes:autostart {AUTOSTART_RETRY_TICKS}t"
    return [
        f"execute unless block {x} {y} {z} {COMMAND_BLOCK} run return run {retry}",
        f"execute as @a[tag={RUNNER_TAG}] run function notes:camera",
        f"tag @a remove {RUNNER_TAG}",
        "function notes:start",
    ]
