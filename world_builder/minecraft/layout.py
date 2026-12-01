"""Geometria do mapa: posição das pistas, portões dos command blocks e câmera."""

import math
from dataclasses import dataclass

from world_builder.settings import LANE_COUNT


CART_SPEED_BLOCKS_PER_TICK = 0.4  # velocidade máxima do minecart em powered rail
AREA_MARGIN = 2  # folga horizontal (blocos) ao redor da área construída
MAX_FILL_BLOCKS = 32_768  # limite padrão do /fill
CAMERA_PITCH_DEGREES = 45
CAMERA_FOV_DEGREES = 43  # FOV horizontal aproximado de um vídeo 9:16 com FOV 70
CAMERA_MARGIN = 1.15  # folga para enquadrar as pistas
CAMERA_ASPECT_RATIO = 16 / 9  # altura / largura do vídeo 9:16
CAMERA_FRONT_MARGIN = 2  # blocos antes dos command blocks que ainda aparecem na tela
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
    camera_fov: float = CAMERA_FOV_DEGREES  # FOV horizontal usado no enquadramento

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
    def camera_vertical_fov(self) -> float:
        half = math.atan(math.tan(math.radians(self.camera_fov / 2)) * CAMERA_ASPECT_RATIO)
        return math.degrees(2 * half)

    @property
    def camera_bottom_angle(self) -> float:
        """Ângulo (radianos, abaixo da horizontal) do raio que passa pela borda inferior da tela."""
        return math.radians(CAMERA_PITCH_DEGREES + self.camera_vertical_fov / 2)

    @property
    def camera_height(self) -> int:
        """Altura mínima em que a borda inferior da tela ainda mostra todas as pistas."""
        half_vertical = math.radians(self.camera_vertical_fov / 2)
        half_horizontal = math.radians(self.camera_fov / 2)
        width = (self.last_lane_x - self.first_lane_x + 3) * CAMERA_MARGIN  # pistas + 2 pilares
        per_height = 2 * math.cos(half_vertical) * math.tan(half_horizontal) / math.sin(self.camera_bottom_angle)
        return math.ceil(width / per_height)

    @property
    def camera_position(self) -> tuple[float, int, int]:
        """A borda inferior da tela fica CAMERA_FRONT_MARGIN blocos antes dos command blocks."""
        reach = self.camera_height / math.tan(self.camera_bottom_angle)
        z = self.origin_z - CAMERA_FRONT_MARGIN - round(reach)
        return self.center_x, self.origin_y + self.camera_height, z

    @property
    def camera_target(self) -> tuple[float, int, int]:
        x, _, z = self.camera_position
        forward = self.camera_height / math.tan(math.radians(CAMERA_PITCH_DEGREES))
        return x, self.origin_y, z + round(forward)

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
