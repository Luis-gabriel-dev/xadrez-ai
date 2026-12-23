"""Avaliação de posições para a análise pós-partida.

`Avaliador` é o contrato. `AvaliadorStockfish` é a implementação real. Os testes usam
avaliadores falsos para não depender do binário.
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import chess
import chess.engine

MATE_CP = 100_000
LIMIAR_MATE_CP = MATE_CP - 1_000


@dataclass(frozen=True)
class Avaliacao:
    nota_brancas: int
    """Centipeões do ponto de vista das brancas. Mate em n vira ±(MATE_CP - n)."""
    melhor_lance: chess.Move | None
    """Melhor lance de quem tem a vez (None se a partida acabou nessa posição)."""

    def nota(self, cor: chess.Color) -> int:
        return self.nota_brancas if cor == chess.WHITE else -self.nota_brancas

    def mate_a_favor(self, cor: chess.Color) -> bool:
        return self.nota(cor) >= LIMIAR_MATE_CP

    def mate_contra(self, cor: chess.Color) -> bool:
        return self.nota(cor) <= -LIMIAR_MATE_CP


class Avaliador(Protocol):
    def avaliar(self, tabuleiro: chess.Board) -> Avaliacao: ...


def avaliacao_de_fim(tabuleiro: chess.Board) -> Avaliacao | None:
    """Avaliação exata de posições terminais (mate ou empate), sem precisar de motor."""
    if tabuleiro.is_checkmate():
        perdeu = tabuleiro.turn
        return Avaliacao(-MATE_CP if perdeu == chess.WHITE else MATE_CP, None)
    if tabuleiro.is_game_over(claim_draw=False):
        return Avaliacao(0, None)
    return None


class AvaliadorComCache:
    """Guarda as avaliações por posição (FEN), para não avaliar duas vezes a mesma posição
    durante a partida (aviso, dica e explicação olham as mesmas posições)."""

    def __init__(self, avaliador: Avaliador, maximo: int = 512) -> None:
        self.avaliador = avaliador
        self.maximo = maximo
        self._cache: dict[str, Avaliacao] = {}

    def avaliar(self, tabuleiro: chess.Board) -> Avaliacao:
        chave = tabuleiro.fen()
        if chave not in self._cache:
            if len(self._cache) >= self.maximo:
                self._cache.pop(next(iter(self._cache)))  # sai a mais antiga
            self._cache[chave] = self.avaliador.avaliar(tabuleiro)
        return self._cache[chave]


def argumentos_sem_janela() -> dict[str, int]:
    """No Windows, o Stockfish abre sem janela própria. Sem isso, o `xadrez-godot.exe`
    empacotado (que não tem console) faz o Windows abrir um console vazio para ele."""
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW}
    return {}


class AvaliadorStockfish:
    """Abre o Stockfish uma vez e avalia posições na profundidade pedida.

    Use como gerenciador de contexto (`with AvaliadorStockfish(...) as av:`) para o
    processo do motor ser fechado no fim.
    """

    def __init__(self, caminho: Path, profundidade: int = 15) -> None:
        if not Path(caminho).exists():
            raise FileNotFoundError(f"Stockfish não encontrado em {caminho}")
        self.profundidade = profundidade
        self._motor = chess.engine.SimpleEngine.popen_uci(str(caminho), **argumentos_sem_janela())

    def avaliar(self, tabuleiro: chess.Board) -> Avaliacao:
        fim = avaliacao_de_fim(tabuleiro)
        if fim is not None:
            return fim
        info = self._motor.analyse(tabuleiro, chess.engine.Limit(depth=self.profundidade))
        nota = info["score"].white().score(mate_score=MATE_CP)
        pv = info.get("pv") or []
        return Avaliacao(nota, pv[0] if pv else None)

    def fechar(self) -> None:
        self._motor.quit()

    def __enter__(self) -> AvaliadorStockfish:
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()
