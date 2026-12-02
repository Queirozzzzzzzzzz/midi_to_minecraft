"""Geometria do mapa: posição das pistas, portões dos command blocks e câmera."""

from dataclasses import dataclass

from world_builder.settings import LANE_COUNT


CART_SPEED_BLOCKS_PER_TICK = 0.4  # velocidade máxima do minecart em powered rail
AREA_MARGIN = 2  # folga horizontal (blocos) ao redor da área construída
MAX_FILL_BLOCKS = 32_768  # limite padrão do /fill
CAMERA_OFFSET_X = 3  # blocos à direita do centro das pistas
CAMERA_HEIGHT = 5  # altura dos pés acima do trilho
CAMERA_BACK = 11  # blocos atrás da linha dos command blocks
CAMERA_TARGET_HEIGHT = 3.5  # altura (acima do trilho) do ponto olhado, no centro do portão
TAIL_RUNOFF_BLOCKS = 32  # trilho extra depois do ponto onde os carrinhos são removidos


@dataclass(frozen=True)
class Layout:
    """Pistas paralelas no eixo Z; os carrinhos viajam de +Z para -Z.

    A linha dos command blocks fica em z = origin_z. Os carrinhos nascem em
    z = origin_z + runway_length e seguem até z = origin_z - tail_length.
    """

    origin_x: int = 0
    origin_y: int = -60  # nível do trilho (superflat padrão: grama em y=-61)
    origin_z: int = 0
    lane_spacing: int = 1  # 1 = pistas coladas lado a lado
    runway_length: int = 32  # distância de spawn até os command blocks
    tail_length: int = 120  # distância percorrida depois dos command blocks
    gate_height: int = 6  # altura do command block acima do trilho
    visual_extension: int = 192  # trilho extra (só visual) além do spawn e do fim

    def lane_x(self, lane: int) -> int:
        return self.origin_x + lane * self.lane_spacing

    @property
    def first_lane_x(self) -> int:
        return self.lane_x(0)

    @property
    def last_lane_x(self) -> int:
        return self.lane_x(LANE_COUNT - 1)

    @property
    def center_x(self) -> float:
        """Coordenada X do centro das pistas (cada pista ocupa um bloco inteiro)."""
        return (self.first_lane_x + self.last_lane_x) / 2 + 0.5

    @property
    def spawn_z(self) -> int:
        return self.origin_z + self.runway_length

    @property
    def end_z(self) -> int:
        return self.origin_z - self.tail_length

    @property
    def rail_z_min(self) -> int:
        """Ponta do trilho atrás do ponto onde os carrinhos são removidos."""
        return self.end_z - TAIL_RUNOFF_BLOCKS

    @property
    def rail_z_max(self) -> int:
        """Ponta do trilho do lado do spawn (estende além do ponto de spawn)."""
        return self.spawn_z + self.visual_extension

    @property
    def camera_position(self) -> tuple[float, float, float]:
        """Ponto de gravação padrão: à direita do centro, atrás do portão, olhando as pistas."""
        return self.center_x + CAMERA_OFFSET_X, self.origin_y + CAMERA_HEIGHT, self.origin_z - CAMERA_BACK

    @property
    def camera_target(self) -> tuple[float, float, float]:
        return self.center_x, self.origin_y + CAMERA_TARGET_HEIGHT, self.origin_z

    @property
    def lead_ticks(self) -> int:
        """Tempo de viagem do ponto de spawn até o command block."""
        return round(self.runway_length / CART_SPEED_BLOCKS_PER_TICK)

    @property
    def build_bounds(self) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
        """Cantos (mínimo, máximo) da área limpa e construída."""
        margin = AREA_MARGIN
        low = (self.first_lane_x - 1 - margin, self.origin_y, self.rail_z_min - margin)
        high = (self.last_lane_x + 1 + margin, self.origin_y + self.gate_height + 2, self.rail_z_max + margin)
        return low, high
