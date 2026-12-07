"""Comentários curtos da IA durante a partida, sempre a partir da memória de erros.

Dois momentos:
- no início, uma saudação que cita a lição mais recente;
- quando a IA chega a uma posição em que já errou e desta vez joga outro lance.

Há um limite de comentários por partida, e cada um tem timeout curto, para a
partida não ficar esperando o LLM.
"""

from __future__ import annotations

import chess

from xadrez3d.memory.banco import Memoria
from xadrez3d.memory.chave import chave_posicao
from xadrez3d.tutor.tutor import Tutor


class Personalidade:
    def __init__(self, tutor: Tutor, memoria: Memoria, *, max_comentarios: int = 3) -> None:
        self.tutor = tutor
        self.memoria = memoria
        self.max_comentarios = max_comentarios
        self.feitos = 0

    @property
    def esgotada(self) -> bool:
        return self.feitos >= self.max_comentarios

    def _contar(self, texto: str | None) -> str | None:
        if texto:
            self.feitos += 1
        return texto

    def inicio(self, nivel: str) -> str | None:
        if self.esgotada:
            return None
        licoes = self.memoria.licoes()
        return self._contar(self.tutor.saudacao(nivel, licoes[-1] if licoes else None))

    def depois_do_lance_da_ia(self, antes: chess.Board, lance: chess.Move) -> str | None:
        """Comenta se a IA já errou nesta posição e agora jogou diferente."""
        if self.esgotada:
            return None
        erros = [
            e
            for e in self.memoria.erros_na_posicao(chave_posicao(antes))
            if e.lance != lance and e.lance in antes.legal_moves and e.categoria != "imprecisao"
        ]
        if not erros:
            return None
        return self._contar(self.tutor.comentario_erro_evitado(antes, lance, erros[0]))
