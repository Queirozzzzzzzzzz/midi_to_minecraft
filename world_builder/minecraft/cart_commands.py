"""Comandos de jogo: spawn dos carrinhos com mobs, sons e limpeza."""

import math

from world_builder.midi.mapping import Rider
from world_builder.minecraft.layout import CART_SPEED_BLOCKS_PER_TICK, Layout
from world_builder.minecraft.schedule import ScheduledCart


ENTITY_TAG = "notecart"
TEAM_NAME = "notes_nocol"
QUEUED_TAG = "queued"
DESPAWN_MARGIN_TICKS = 5
SOUND_SOURCE = "record"
PLAY_GAIN = 4.0  # volume do playsound = velocity * ganho (volume maior = alcance maior)
MIN_VOLUME = 0.1
MOB_FLAGS = (
    'Silent:1b,NoAI:1b,Invulnerable:1b,PersistenceRequired:1b,Rotation:[180.0f,0.0f],'
    'DeathLootTable:"minecraft:empty"'
)
AREA_MARGIN_BLOCKS = 2
AREA_HEIGHT_ABOVE_RAIL = 12


def _rider_nbt(riders: tuple[Rider, ...]) -> str:
    """NBT aninhado: o primeiro mob monta o carrinho e cada seguinte monta o anterior."""
    first, rest = riders[0], riders[1:]
    passengers = f",Passengers:[{_rider_nbt(rest)}]" if rest else ""
    return f'{{id:"{first.voice.mob}",{MOB_FLAGS},Tags:["{ENTITY_TAG}"]{passengers}}}'


def summon_command(scheduled: ScheduledCart, layout: Layout) -> str:
    cart = scheduled.cart
    x = layout.lane_x(cart.lane) + 0.5
    z = layout.spawn_z + 0.5
    motion = f"[0.0d,0.0d,{-CART_SPEED_BLOCKS_PER_TICK}d]"
    nbt = f'{{Motion:{motion},Tags:["{ENTITY_TAG}"],Passengers:[{_rider_nbt(cart.riders)}]}}'
    return f"summon minecraft:minecart {x:g} {layout.origin_y} {z:g} {nbt}"


def playsound_commands(scheduled: ScheduledCart, layout: Layout) -> list[str]:
    cart = scheduled.cart
    x = layout.lane_x(cart.lane) + 0.5
    y = layout.origin_y + 1
    z = layout.origin_z + 0.5
    return [
        "playsound {} {} @a {:g} {} {:g} {:g} {:g}".format(
            rider.voice.sound, SOUND_SOURCE, x, y, z,
            round(max(rider.volume, MIN_VOLUME) * PLAY_GAIN, 2), rider.playsound_pitch,
        )
        for rider in cart.riders
    ]


def _selector_box(layout: Layout, z_min: int, z_max: int) -> str:
    """Argumentos x,y,z,dx,dy,dz cobrindo as pistas entre z_min e z_max (inclusive)."""
    x = layout.first_lane_x - AREA_MARGIN_BLOCKS
    y = layout.origin_y - AREA_MARGIN_BLOCKS
    dx = layout.last_lane_x - layout.first_lane_x + 2 * AREA_MARGIN_BLOCKS
    return f"x={x},y={y},z={z_min},dx={dx},dy={AREA_HEIGHT_ABOVE_RAIL},dz={z_max - z_min}"


def cleanup_commands(layout: Layout) -> list[str]:
    """Remove carrinhos e mobs no fim da pista, longe da câmera, junto com itens e orbs de XP."""
    area = _selector_box(layout, layout.rail_z_min - AREA_MARGIN_BLOCKS, layout.end_z)
    return [
        f"kill @e[tag={ENTITY_TAG},{area}]",
        f"kill @e[type=minecraft:item,{area}]",
        f"kill @e[type=minecraft:experience_orb,{area}]",
    ]


def batch_tag(batch_tick: int) -> str:
    return f"batch{batch_tick}"


def team_setup_commands() -> list[str]:
    """Time sem colisão: carrinhos e mobs não empurram uns aos outros."""
    return [f"team add {TEAM_NAME}", f"team modify {TEAM_NAME} collisionRule never"]


def register_spawn_commands(batch_tick: int) -> list[str]:
    """Põe as entidades recém-criadas no time sem colisão e marca o lote para remoção."""
    fresh = f"@e[tag={ENTITY_TAG},tag=!{QUEUED_TAG}]"
    return [
        f"team join {TEAM_NAME} {fresh}",
        f"tag {fresh} add {batch_tag(batch_tick)}",
        f"tag {fresh} add {QUEUED_TAG}",
    ]


def despawn_commands(batch_tick: int) -> list[str]:
    return [f"kill @e[tag={batch_tag(batch_tick)}]"]


def despawn_delay_ticks(layout: Layout) -> int:
    """Tempo até um lote chegar ao ponto de remoção (com folga)."""
    return math.ceil((layout.spawn_z - layout.end_z) / CART_SPEED_BLOCKS_PER_TICK) + DESPAWN_MARGIN_TICKS


def where_commands() -> list[str]:
    """Mostra a posição e a velocidade de alguns carrinhos (diagnóstico)."""
    report = (
        '[{"text":"carrinho z="},{"nbt":"Pos[2]","entity":"@s"},'
        '{"text":" vz="},{"nbt":"Motion[2]","entity":"@s"}]'
    )
    return [f"execute as @e[type=minecraft:minecart,tag={ENTITY_TAG},limit=6] run tellraw @a {report}"]
