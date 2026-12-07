"""Acha e classifica os erros da IA numa partida.

Perda = nota do melhor lance − nota depois do lance jogado, do ponto de vista da IA.
As notas são limitadas a ±`LIMITE_NOTA` antes da subtração: passar de +15 para +9 numa
posição ganha não é "erro grave", mas deixar um mate ou entregar um mate é.
"""

from __future__ import annotations

from dataclasses import dataclass

import chess

from xadrez3d.analysis.avaliador import Avaliacao, Avaliador
from xadrez3d.memory.chave import chave_posicao

LIMITE_NOTA = 1_000

VALOR = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 100,
}


@dataclass(frozen=True)
class Limiares:
    imprecisao: int = 50
    erro: int = 100
    erro_grave: int = 300

    def categoria(self, perda_cp: int) -> str | None:
        if perda_cp >= self.erro_grave:
            return "erro_grave"
        if perda_cp >= self.erro:
            return "erro"
        if perda_cp >= self.imprecisao:
            return "imprecisao"
        return None


@dataclass(frozen=True)
class LanceAnalisado:
    """Um lance analisado, com a perda calculada. `categoria` é None quando o lance foi bom."""

    meio_lance: int
    """Índice do lance na partida (0 = primeiro lance)."""
    fen: str
    chave_posicao: str
    lance: chess.Move
    melhor_lance: chess.Move | None
    perda_cp: int
    categoria: str | None
    tipo: str | None
    cor: chess.Color = chess.WHITE
    """Quem jogou o lance."""
    nota_antes: int = 0
    """Nota da posição antes do lance, do ponto de vista de quem jogou (sem limite)."""
    nota_depois: int = 0
    """Nota da posição depois do lance, do ponto de vista de quem jogou (sem limite)."""
    resposta: chess.Move | None = None
    """Melhor resposta do adversário depois do lance (do Stockfish)."""


def _limitar(nota: int) -> int:
    return max(-LIMITE_NOTA, min(LIMITE_NOTA, nota))


def calcular_perda(lance: chess.Move, antes: Avaliacao, depois: Avaliacao, cor: chess.Color) -> int:
    if antes.melhor_lance is not None and lance == antes.melhor_lance:
        return 0
    return max(0, _limitar(antes.nota(cor)) - _limitar(depois.nota(cor)))


def tipo_do_erro(
    tabuleiro_antes: chess.Board,
    lance: chess.Move,
    antes: Avaliacao,
    depois: Avaliacao,
) -> str:
    """Classifica o erro com regras simples, olhando a melhor resposta do adversário.

    Tipos: mate_nao_visto, mate_permitido, peca_pendurada, troca_ruim, garfo_sofrido, posicional.
    """
    cor = tabuleiro_antes.turn
    if antes.mate_a_favor(cor) and not depois.mate_a_favor(cor):
        return "mate_nao_visto"
    if depois.mate_contra(cor) and not antes.mate_contra(cor):
        return "mate_permitido"

    resposta = depois.melhor_lance
    if resposta is None:
        return "posicional"
    b = tabuleiro_antes.copy(stack=False)
    b.push(lance)
    if resposta not in b.legal_moves:
        return "posicional"

    if b.is_capture(resposta):
        capturada = b.piece_type_at(resposta.to_square)  # None no en passant (peão)
        if capturada is not None and capturada != chess.PAWN:
            defendida = b.is_attacked_by(cor, resposta.to_square)
            return "troca_ruim" if defendida else "peca_pendurada"

    b.push(resposta)
    atacante = b.piece_at(resposta.to_square)
    if atacante is not None:
        alvos = [
            casa
            for casa in b.attacks(resposta.to_square)
            if b.color_at(casa) == cor
            and b.piece_type_at(casa) != chess.PAWN
            and (
                VALOR[b.piece_type_at(casa)] > VALOR[atacante.piece_type]
                or not b.is_attacked_by(cor, casa)
            )
        ]
        if len(alvos) >= 2:
            return "garfo_sofrido"
    return "posicional"


def analisar_lances_ia(
    partida: chess.Board,
    cor_ia: chess.Color,
    avaliador: Avaliador,
    limiares: Limiares | None = None,
) -> list[LanceAnalisado]:
    """Analisa só os lances de `cor_ia` em `partida` (um tabuleiro com o histórico)."""
    return analisar_partida(partida, avaliador, limiares, cores=(cor_ia,))


def analisar_partida(
    partida: chess.Board,
    avaliador: Avaliador,
    limiares: Limiares | None = None,
    cores: tuple[chess.Color, ...] = (chess.WHITE, chess.BLACK),
) -> list[LanceAnalisado]:
    """Analisa os lances das `cores` pedidas em `partida` (um tabuleiro com o histórico).

    Cada posição é avaliada uma vez só: a nota depois de um lance é a mesma posição
    "antes" do lance seguinte.
    """
    limiares = limiares or Limiares()
    b = partida.root()
    lances = list(partida.move_stack)
    cache: dict[int, Avaliacao] = {}

    def avaliar(i: int, tabuleiro: chess.Board) -> Avaliacao:
        if i not in cache:
            cache[i] = avaliador.avaliar(tabuleiro)
        return cache[i]

    resultado: list[LanceAnalisado] = []
    for i, lance in enumerate(lances):
        cor = b.turn
        if cor not in cores:
            b.push(lance)
            continue
        antes = avaliar(i, b)
        fen, chave = b.fen(), chave_posicao(b)
        tabuleiro_antes = b.copy()
        b.push(lance)
        depois = avaliar(i + 1, b)

        perda = calcular_perda(lance, antes, depois, cor)
        categoria = limiares.categoria(perda)
        tipo = tipo_do_erro(tabuleiro_antes, lance, antes, depois) if categoria else None
        resultado.append(
            LanceAnalisado(
                meio_lance=i,
                fen=fen,
                chave_posicao=chave,
                lance=lance,
                melhor_lance=antes.melhor_lance,
                perda_cp=perda,
                categoria=categoria,
                tipo=tipo,
                cor=cor,
                nota_antes=antes.nota(cor),
                nota_depois=depois.nota(cor),
                resposta=depois.melhor_lance,
            )
        )
    return resultado
