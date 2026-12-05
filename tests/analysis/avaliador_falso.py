"""Avaliador falso para testes: notas fixas por posição, sem Stockfish."""

import chess

from xadrez3d.analysis.avaliador import Avaliacao, avaliacao_de_fim
from xadrez3d.memory.chave import chave_posicao


class AvaliadorFalso:
    """Devolve a avaliação cadastrada para a posição; as outras valem 0 sem melhor lance."""

    def __init__(self, notas: dict[str, Avaliacao] | None = None) -> None:
        self.notas = dict(notas or {})
        self.chamadas = 0

    def definir(self, tabuleiro: chess.Board, nota_brancas: int, melhor: str | None = None):
        lance = chess.Move.from_uci(melhor) if melhor else None
        self.notas[chave_posicao(tabuleiro)] = Avaliacao(nota_brancas, lance)

    def avaliar(self, tabuleiro: chess.Board) -> Avaliacao:
        self.chamadas += 1
        fim = avaliacao_de_fim(tabuleiro)
        if fim is not None:
            return fim
        return self.notas.get(chave_posicao(tabuleiro), Avaliacao(0, None))
