"""A matemática da câmera orbital, separada do Ursina para ser testada sem janela."""

from __future__ import annotations

import math
from dataclasses import dataclass

import chess

from xadrez3d.ui_3d.coordenadas import CENTRO


@dataclass
class Orbita:
    """Câmera presa a uma esfera em volta do centro do tabuleiro.

    `horizontal` = 0 olha das brancas (de trás da fileira 1); 180, das pretas.
    `vertical` é a altura em graus (90 = de cima)."""

    horizontal: float = 0.0
    vertical: float = 55.0
    distancia: float = 16.5
    min_vertical: float = 12.0
    max_vertical: float = 88.0
    min_distancia: float = 6.0
    max_distancia: float = 26.0
    sensibilidade: float = 200.0
    """Graus por unidade de movimento do mouse (o Ursina mede o mouse em frações da tela)."""

    @classmethod
    def para_cor(cls, cor: chess.Color) -> Orbita:
        return cls(horizontal=0.0 if cor == chess.WHITE else 180.0)

    def girar(self, dx: float, dy: float) -> None:
        """Arrastar o mouse: dx gira em volta do tabuleiro, dy sobe ou desce."""
        self.horizontal = (self.horizontal + dx * self.sensibilidade) % 360
        self.vertical = min(
            self.max_vertical, max(self.min_vertical, self.vertical - dy * self.sensibilidade)
        )

    def zoom(self, passos: float) -> None:
        """Passos positivos aproximam."""
        self.distancia = min(
            self.max_distancia, max(self.min_distancia, self.distancia * (0.9**passos))
        )

    def virar(self) -> None:
        self.horizontal = (self.horizontal + 180) % 360

    def posicao(self) -> tuple[float, float, float]:
        h, v = math.radians(self.horizontal), math.radians(self.vertical)
        plano = self.distancia * math.cos(v)
        cx, cy, cz = CENTRO
        return (
            cx - plano * math.sin(h),
            cy + self.distancia * math.sin(v),
            cz - plano * math.cos(h),
        )

    def rotacao(self) -> tuple[float, float, float]:
        """A rotação da câmera (inclinação, giro, 0), em graus, olhando para o centro.

        Calculada direto, sem o `look_at` do Ursina, que deixava a câmera de cabeça para
        baixo quando ela passava para o lado das pretas."""
        return (self.vertical, self.horizontal, 0.0)
