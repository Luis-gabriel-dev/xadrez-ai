"""Estado de uma partida: envolve o `chess.Board` e cuida do fim de jogo e do PGN.

Todas as regras vêm do python-chess. Aqui não há nenhuma lógica de movimentação.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path

import chess
import chess.pgn

from xadrez3d.core.aberturas import nome_da_abertura


class LanceIlegal(ValueError):
    """O lance não é legal na posição atual."""


class MotivoFim(Enum):
    XEQUE_MATE = "xeque-mate"
    AFOGAMENTO = "afogamento"
    MATERIAL_INSUFICIENTE = "material insuficiente"
    REPETICAO = "repetição de posição"
    CINQUENTA_LANCES = "regra dos 50 lances"
    TEMPO = "tempo"


_MOTIVOS = {
    chess.Termination.CHECKMATE: MotivoFim.XEQUE_MATE,
    chess.Termination.STALEMATE: MotivoFim.AFOGAMENTO,
    chess.Termination.INSUFFICIENT_MATERIAL: MotivoFim.MATERIAL_INSUFICIENTE,
    chess.Termination.FIVEFOLD_REPETITION: MotivoFim.REPETICAO,
    chess.Termination.SEVENTYFIVE_MOVES: MotivoFim.CINQUENTA_LANCES,
}


@dataclass(frozen=True)
class FimDeJogo:
    motivo: MotivoFim
    vencedor: chess.Color | None  # None = empate
    resultado: str  # "1-0", "0-1" ou "1/2-1/2"

    def descricao(self) -> str:
        if self.motivo == MotivoFim.TEMPO:
            if self.vencedor is None:
                return "Empate: o tempo acabou, mas quem sobrou não tem material para dar mate."
            cor = "brancas" if self.vencedor == chess.WHITE else "pretas"
            return f"Vitória das {cor}: o tempo do adversário acabou."
        if self.vencedor is None:
            return f"Empate por {self.motivo.value}."
        cor = "brancas" if self.vencedor == chess.WHITE else "pretas"
        return f"Vitória das {cor} por {self.motivo.value}."


class Partida:
    """Uma partida em andamento.

    A repetição tripla e a regra dos 50 lances encerram a partida automaticamente:
    ninguém precisa "reivindicar" o empate. Isso deixa o jogo mais simples para iniciantes.
    """

    def __init__(
        self,
        fen: str | None = None,
        *,
        brancas: str = "?",
        pretas: str = "?",
        cabecalhos: dict[str, str] | None = None,
    ) -> None:
        self._tabuleiro = chess.Board(fen) if fen else chess.Board()
        self.brancas = brancas
        self.pretas = pretas
        self.cabecalhos = dict(cabecalhos or {})
        self.inicio = datetime.now()
        self._fim_por_tempo: FimDeJogo | None = None

    @property
    def tabuleiro(self) -> chess.Board:
        """Uma cópia do tabuleiro, com o histórico. Mexer nela não altera a partida."""
        return self._tabuleiro.copy()

    @property
    def vez(self) -> chess.Color:
        return self._tabuleiro.turn

    @property
    def lances(self) -> list[chess.Move]:
        return list(self._tabuleiro.move_stack)

    def lances_legais(self) -> list[chess.Move]:
        return list(self._tabuleiro.legal_moves)

    def fazer_lance(self, lance: chess.Move) -> str:
        """Joga o lance e devolve a notação SAN dele. Levanta `LanceIlegal` se não puder."""
        if self.terminou:
            raise LanceIlegal("a partida já terminou")
        if not self._tabuleiro.is_legal(lance):
            raise LanceIlegal(f"{lance.uci()} não é legal nesta posição")
        san = self._tabuleiro.san(lance)
        self._tabuleiro.push(lance)
        return san

    def encerrar_por_tempo(self, cor: chess.Color) -> FimDeJogo:
        """O tempo de `cor` acabou. O adversário ganha, a menos que não tenha material para
        dar mate (aí é empate, como na regra oficial)."""
        adversario = not cor
        if self._tabuleiro.has_insufficient_material(adversario):
            fim = FimDeJogo(MotivoFim.TEMPO, None, "1/2-1/2")
        else:
            fim = FimDeJogo(MotivoFim.TEMPO, adversario, "1-0" if adversario else "0-1")
        self._fim_por_tempo = fim
        return fim

    def desfazer(self) -> chess.Move | None:
        """Volta um lance (meio-lance). Devolve o lance desfeito ou None se não houver."""
        if self._fim_por_tempo is not None:
            return None
        if not self._tabuleiro.move_stack:
            return None
        return self._tabuleiro.pop()

    def fim(self) -> FimDeJogo | None:
        """Como a partida acabou, ou None se ela continua."""
        if self._fim_por_tempo is not None:
            return self._fim_por_tempo
        t = self._tabuleiro
        resultado = t.outcome(claim_draw=False)
        if resultado is not None:
            return FimDeJogo(
                motivo=_MOTIVOS[resultado.termination],
                vencedor=resultado.winner,
                resultado=resultado.result(),
            )
        # Com claim_draw=True o python-chess também conta empates que só *poderiam* ser
        # reivindicados no próximo lance. Aqui só vale o que já aconteceu no tabuleiro.
        if t.is_repetition(3):
            return FimDeJogo(MotivoFim.REPETICAO, None, "1/2-1/2")
        if t.halfmove_clock >= 100:
            return FimDeJogo(MotivoFim.CINQUENTA_LANCES, None, "1/2-1/2")
        return None

    @property
    def terminou(self) -> bool:
        return self.fim() is not None

    def pgn(self) -> str:
        jogo = chess.pgn.Game.from_board(self._tabuleiro)
        jogo.headers["Event"] = "xadrez3d"
        jogo.headers["Date"] = self.inicio.strftime("%Y.%m.%d")
        jogo.headers["White"] = self.brancas
        jogo.headers["Black"] = self.pretas
        fim = self.fim()
        jogo.headers["Result"] = fim.resultado if fim else "*"
        if fim:
            jogo.headers["Termination"] = fim.motivo.value
        abertura = nome_da_abertura(self._tabuleiro)
        if abertura:
            jogo.headers["Opening"] = abertura
        for chave, valor in self.cabecalhos.items():
            jogo.headers[chave] = valor
        return str(jogo)

    def salvar_pgn(self, pasta: Path) -> Path:
        """Grava o PGN em `pasta` (criada se preciso) e devolve o caminho do arquivo."""
        pasta.mkdir(parents=True, exist_ok=True)
        base = self.inicio.strftime("%Y%m%d-%H%M%S")
        caminho = pasta / f"{base}.pgn"
        n = 1
        while caminho.exists():
            n += 1
            caminho = pasta / f"{base}-{n}.pgn"
        caminho.write_text(self.pgn() + "\n", encoding="utf-8")
        return caminho
