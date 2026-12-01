"""Calcula quando cada carrinho nasce e quando sua nota deve tocar."""

from dataclasses import dataclass

from world_builder.midi.mapping import Cart
from world_builder.minecraft.layout import Layout


SPAWN_OFFSET_TICKS = 1  # schedule não aceita atraso 0; a música começa 1 tick após o /start
MIN_SAME_LANE_GAP_TICKS = 3  # carrinho tem ~1 bloco; a 0.4 bloco/tick precisa de >2.5 ticks de folga


@dataclass(frozen=True)
class ScheduledCart:
    cart: Cart
    spawn_tick: int  # quando o carrinho nasce (ticks após o /start)
    sound_tick: int  # quando a nota toca (a música nunca é adiada)


def build_schedule(carts: list[Cart], layout: Layout) -> list[ScheduledCart]:
    """Agenda os carrinhos. Se dois ficariam colados na mesma pista, o segundo nasce
    mais tarde (no máximo alguns ticks), mas o som continua no tick original."""
    last_spawn_by_lane: dict[int, int] = {}
    scheduled = []
    for cart in sorted(carts, key=lambda c: (c.tick, c.lane)):
        spawn = cart.tick + SPAWN_OFFSET_TICKS
        if cart.lane in last_spawn_by_lane:
            spawn = max(spawn, last_spawn_by_lane[cart.lane] + MIN_SAME_LANE_GAP_TICKS)
        last_spawn_by_lane[cart.lane] = spawn
        sound = cart.tick + SPAWN_OFFSET_TICKS + layout.lead_ticks
        scheduled.append(ScheduledCart(cart, spawn, sound))
    return scheduled


def group_by_tick(items: list[ScheduledCart], attribute: str) -> dict[int, list[ScheduledCart]]:
    grouped: dict[int, list[ScheduledCart]] = {}
    for item in items:
        grouped.setdefault(getattr(item, attribute), []).append(item)
    return dict(sorted(grouped.items()))
