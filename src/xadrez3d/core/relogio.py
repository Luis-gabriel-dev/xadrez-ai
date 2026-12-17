"""Relógio de xadrez: tempo inicial e incremento por lance (ex.: 10+5).

O relógio só conta o tempo; quem decide o que acontece quando ele zera é a partida
(`Partida.encerrar_por_tempo`). A hora vem de uma função injetável, para os testes não
precisarem esperar.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass

import chess


@dataclass(frozen=True)
class ControleDeTempo:
    inicial_s: float
    incremento_s: float = 0.0

    @classmethod
    def ler(cls, texto: str) -> ControleDeTempo:
        """ "10+5" = 10 minutos e 5 segundos por lance; "3" = 3 minutos sem incremento."""
        achado = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(?:\+\s*(\d+))?\s*", texto)
        if not achado:
            raise ValueError(f"relógio inválido: {texto!r} (use minutos+segundos, ex.: 10+5)")
        minutos = float(achado.group(1).replace(",", "."))
        incremento = int(achado.group(2) or 0)
        if minutos <= 0:
            raise ValueError("o tempo inicial precisa ser maior que zero")
        return cls(minutos * 60, incremento)

    @property
    def descricao(self) -> str:
        """Como as pessoas falam: "10+5"."""
        return f"{self.inicial_s / 60:g}+{self.incremento_s:g}"

    @property
    def pgn(self) -> str:
        """O cabeçalho `TimeControl` do PGN: "600+5"."""
        return f"{self.inicial_s:g}+{self.incremento_s:g}"


class Relogio:
    def __init__(
        self, controle: ControleDeTempo, agora: Callable[[], float] = time.monotonic
    ) -> None:
        self.controle = controle
        self._agora = agora
        self._restante = {chess.WHITE: controle.inicial_s, chess.BLACK: controle.inicial_s}
        self.vez: chess.Color | None = None
        """De quem é o relógio que está correndo (None = parado)."""
        self._desde = 0.0

    def iniciar(self, cor: chess.Color) -> None:
        """Começa (ou volta) a correr o relógio de `cor`."""
        self.vez = cor
        self._desde = self._agora()

    def restante(self, cor: chess.Color) -> float:
        """Segundos que `cor` ainda tem (nunca negativo), contando o que está correndo."""
        r = self._restante[cor]
        if self.vez == cor:
            r -= self._agora() - self._desde
        return max(0.0, r)

    def estourou(self) -> chess.Color | None:
        """A cor cujo tempo acabou, ou None."""
        if self.vez is not None and self.restante(self.vez) <= 0:
            return self.vez
        return None

    def apertar(self) -> None:
        """Quem tinha a vez jogou: desconta o tempo, soma o incremento e passa a vez."""
        if self.vez is None:
            return
        cor = self.vez
        self._restante[cor] = self.restante(cor) + self.controle.incremento_s
        self.iniciar(not cor)

    def parar(self) -> None:
        if self.vez is not None:
            self._restante[self.vez] = self.restante(self.vez)
        self.vez = None


def formatar(segundos: float) -> str:
    """ "9:05"; com menos de 10 s, com décimos: "0:07.3"."""
    if segundos < 10:
        return f"0:{segundos:04.1f}"
    total = int(segundos)
    return f"{total // 60}:{total % 60:02d}"
