"""Replays: uma partida lance a lance, para rever na tela, e a lista das partidas gravadas.

Tudo sai do PGN guardado (ou do tabuleiro da partida que acabou de terminar), com as regras
do python-chess: as posições, o que anda em cada lance e o som dele vêm prontos daqui.
"""

from __future__ import annotations

import io
from collections.abc import Iterable
from dataclasses import dataclass

import chess
import chess.pgn

from xadrez3d.aplicacao.controlador import historico_san
from xadrez3d.memory.banco import PartidaGravada

VITORIA, DERROTA, EMPATE, INCOMPLETA = "vitoria", "derrota", "empate", "incompleta"


def desfecho(resultado: str, cor_jogador: chess.Color) -> str:
    """Como a partida acabou para quem jogou contra a IA."""
    if resultado == "1/2-1/2":
        return EMPATE
    if resultado == "1-0":
        return VITORIA if cor_jogador == chess.WHITE else DERROTA
    if resultado == "0-1":
        return VITORIA if cor_jogador == chess.BLACK else DERROTA
    return INCOMPLETA


TEXTO_DO_DESFECHO = {
    VITORIA: "Você venceu",
    DERROTA: "A IA venceu",
    EMPATE: "Empate",
    INCOMPLETA: "Partida encerrada",
}


@dataclass(frozen=True)
class Quadro:
    """Uma posição do replay: a inicial (sem lance) ou a que um lance deixou."""

    tabuleiro: chess.Board
    antes: chess.Board | None = None
    lance: chess.Move | None = None


@dataclass(frozen=True)
class Replay:
    inicial: chess.Board
    lances: tuple[chess.Move, ...]
    cor_jogador: chess.Color
    resultado: str = "*"
    motivo: str = ""
    """Como acabou ("xeque-mate", "tempo"...), ou "" se a pessoa parou a partida."""
    data: str = ""
    """Data e hora ISO ("2026-12-19T14:32:05")."""
    nivel: int | None = None
    modo: str = ""
    abertura: str | None = None
    partida_id: int | None = None
    """A partida no banco, ou None se ela ainda não foi gravada (a análise não terminou)."""
    favorita: bool = False

    @property
    def desfecho(self) -> str:
        return desfecho(self.resultado, self.cor_jogador)

    def final(self) -> chess.Board:
        """A última posição, com todos os lances no histórico."""
        b = self.inicial.copy(stack=False)
        for lance in self.lances:
            b.push(lance)
        return b

    def quadros(self) -> list[Quadro]:
        """A posição inicial e a de depois de cada lance, em ordem."""
        b = self.inicial.copy(stack=False)
        quadros = [Quadro(b.copy(stack=False))]
        for lance in self.lances:
            antes = b.copy(stack=False)
            b.push(lance)
            quadros.append(Quadro(b.copy(stack=False), antes, lance))
        return quadros

    def historico(self) -> list[str]:
        """Os lances em linhas "1. e4 e5", como na partida."""
        return historico_san(self.final())


def replay_do_tabuleiro(
    tabuleiro: chess.Board, cor_jogador: chess.Color, **dados: object
) -> Replay:
    """O replay de uma partida que está na memória (a que acabou de terminar): `tabuleiro`
    traz os lances no histórico, desde a posição em que ela começou."""
    return Replay(
        inicial=tabuleiro.root(),
        lances=tuple(tabuleiro.move_stack),
        cor_jogador=cor_jogador,
        **dados,  # type: ignore[arg-type]
    )


def _ler_pgn(pgn: str) -> chess.pgn.Game | None:
    try:
        return chess.pgn.read_game(io.StringIO(pgn))
    except (ValueError, KeyError):
        return None


def replay_da_gravada(partida: PartidaGravada) -> Replay:
    """O replay de uma partida do banco, a partir do PGN dela."""
    jogo = _ler_pgn(partida.pgn)
    if jogo is None:
        inicial, lances, cabecalhos = chess.Board(), (), {}
    else:
        inicial, lances, cabecalhos = jogo.board(), tuple(jogo.mainline_moves()), jogo.headers
    return Replay(
        inicial=inicial,
        lances=lances,
        cor_jogador=not partida.cor_ia,
        resultado=partida.resultado,
        motivo=cabecalhos.get("Termination", ""),
        data=partida.data,
        nivel=partida.nivel,
        modo=partida.modo,
        abertura=cabecalhos.get("Opening"),
        partida_id=partida.id,
        favorita=partida.favorita,
    )


@dataclass(frozen=True)
class ItemReplay:
    """Uma linha da lista de replays."""

    id: int
    data: str
    resultado: str
    cor_jogador: chess.Color
    nivel: int
    modo: str
    lances: int
    """Lances completos (um das brancas e um das pretas contam como um)."""
    abertura: str | None
    favorita: bool

    @property
    def desfecho(self) -> str:
        return desfecho(self.resultado, self.cor_jogador)


def item_da_lista(partida: PartidaGravada) -> ItemReplay:
    r = replay_da_gravada(partida)
    return ItemReplay(
        id=partida.id,
        data=partida.data,
        resultado=partida.resultado,
        cor_jogador=r.cor_jogador,
        nivel=partida.nivel,
        modo=partida.modo,
        lances=(len(r.lances) + 1) // 2,
        abertura=r.abertura,
        favorita=partida.favorita,
    )


def lista_de_replays(partidas: Iterable[PartidaGravada]) -> list[ItemReplay]:
    """As partidas com lances, as favoritas antes e, em cada grupo, as mais novas antes."""
    itens = [item for item in map(item_da_lista, partidas) if item.lances > 0]
    return sorted(itens, key=lambda i: (not i.favorita, -i.id))
