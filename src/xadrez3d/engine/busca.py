"""Busca negamax com poda alfa-beta, quiescência e aprofundamento iterativo.

Convenção: toda nota é do ponto de vista de quem tem a vez no nó (negamax).
Mate vale `MATE - ply`, então o mate mais rápido tem nota maior.
O tabuleiro é alterado só com push/pop e volta ao estado original no fim,
exceto quando a busca é interrompida por tempo. Por isso `buscar` trabalha numa cópia.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import chess

from xadrez3d.engine.avaliacao import VALOR_PECA, avaliar

MATE = 100_000
INFINITO = 1_000_000
LIMIAR_MATE = MATE - 1_000  # notas acima disso são mate forçado
_MAX_PLY = 128
_CHECAR_TEMPO_A_CADA = 1024

# Tipos de entrada na tabela de transposição.
_EXATO, _INFERIOR, _SUPERIOR = 0, 1, 2


class TempoEsgotado(Exception):
    """Interrompe a busca quando o prazo acaba."""


def e_mate(nota: int) -> bool:
    return abs(nota) >= LIMIAR_MATE


@dataclass
class ResultadoBusca:
    melhor: chess.Move
    nota: int
    """Nota do melhor lance, do ponto de vista de quem joga na raiz."""
    notas: dict[chess.Move, int]
    """Nota de cada lance da raiz. Exata para o melhor e para quem ficou a até
    `margem_cp` dele; as outras são limites superiores (o lance é pelo menos tão ruim)."""
    profundidade: int
    """Última profundidade concluída."""
    nos: int = 0
    tempo_s: float = 0.0
    linha: list[chess.Move] = field(default_factory=list)


def _valor_ordem(tipo: chess.PieceType | None) -> int:
    return VALOR_PECA[tipo] if tipo else VALOR_PECA[chess.PAWN]


def _chave(b: chess.Board) -> tuple:
    # API interna do python-chess, ~20x mais rápida que chess.polyglot.zobrist_hash.
    # Identifica peças, vez, roque e en passant (o mesmo que a regra de repetição usa).
    return b._transposition_key()


def _material_insuficiente(b: chess.Board) -> bool:
    # Com 5 peças ou mais nunca é insuficiente; o teste barato evita a chamada completa.
    return chess.popcount(b.occupied) <= 4 and b.is_insufficient_material()


def _nota_para_tt(nota: int, ply: int) -> int:
    """Mate é guardado relativo ao nó, não à raiz, para valer vindo de outro caminho."""
    if nota >= LIMIAR_MATE:
        return nota + ply
    if nota <= -LIMIAR_MATE:
        return nota - ply
    return nota


def _nota_do_tt(nota: int, ply: int) -> int:
    if nota >= LIMIAR_MATE:
        return nota - ply
    if nota <= -LIMIAR_MATE:
        return nota + ply
    return nota


class _Busca:
    def __init__(self, profundidade_quiescencia: int, prazo: float | None) -> None:
        self.qprof = profundidade_quiescencia
        self.prazo = prazo
        self.nos = 0
        self.matadores: list[list[chess.Move]] = [[] for _ in range(_MAX_PLY)]
        self.prazo_ativo = False
        self.tt: dict[tuple, tuple[int, int, int, chess.Move | None]] = {}

    # ------------------------------------------------------------------ utilidades

    def _contar_no(self) -> None:
        self.nos += 1
        if (
            self.prazo_ativo
            and self.nos % _CHECAR_TEMPO_A_CADA == 0
            and time.monotonic() > self.prazo
        ):
            raise TempoEsgotado

    def _ordenar(
        self, b: chess.Board, lances: list[chess.Move], ply: int, primeiro: chess.Move | None
    ) -> list[chess.Move]:
        matadores = self.matadores[ply] if ply < _MAX_PLY else []

        def chave(m: chess.Move) -> int:
            if m == primeiro:
                return -10_000_000
            if b.is_capture(m):
                vitima = b.piece_type_at(m.to_square)  # None no en passant
                atacante = b.piece_type_at(m.from_square)
                # MVV-LVA: vítima mais valiosa primeiro, atacante mais barato primeiro.
                return -(1_000_000 + _valor_ordem(vitima) * 10 - _valor_ordem(atacante))
            if m.promotion:
                return -(900_000 + VALOR_PECA[m.promotion])
            if m in matadores:
                return -800_000
            if b.gives_check(m):
                return -700_000
            return 0

        return sorted(lances, key=chave)

    def _guardar_matador(self, m: chess.Move, ply: int) -> None:
        if ply >= _MAX_PLY:
            return
        lista = self.matadores[ply]
        if m not in lista:
            lista.insert(0, m)
            del lista[2:]

    # ------------------------------------------------------------------ busca

    def negamax(self, b: chess.Board, prof: int, alfa: int, beta: int, ply: int) -> int:
        # Empates que não dependem de haver lances: testados antes de ir para a quiescência,
        # para valerem também na última camada. Nenhum deles pode ser xeque-mate.
        if b.halfmove_clock >= 4 and b.is_repetition(2):
            return 0  # repetir é empate; já na primeira repetição, para a busca não girar
        if _material_insuficiente(b):
            return 0
        if prof <= 0 or ply >= _MAX_PLY - 1:
            return self.quiescencia(b, alfa, beta, ply, self.qprof)
        self._contar_no()

        chave = _chave(b)
        lance_tt = None
        entrada = self.tt.get(chave)
        if entrada is not None:
            tprof, tnota, ttipo, lance_tt = entrada
            if tprof >= prof:
                tnota = _nota_do_tt(tnota, ply)
                if (
                    ttipo == _EXATO
                    or (ttipo == _INFERIOR and tnota >= beta)
                    or (ttipo == _SUPERIOR and tnota <= alfa)
                ):
                    return tnota

        lances = list(b.legal_moves)
        if not lances:
            return -(MATE - ply) if b.is_check() else 0
        if b.halfmove_clock >= 100:
            return 0  # 50 lances: só depois de ver que não é mate

        alfa_original = alfa
        melhor, melhor_lance = -INFINITO, None
        for m in self._ordenar(b, lances, ply, lance_tt):
            b.push(m)
            nota = -self.negamax(b, prof - 1, -beta, -alfa, ply + 1)
            b.pop()
            if nota > melhor:
                melhor, melhor_lance = nota, m
            if nota > alfa:
                alfa = nota
            if alfa >= beta:
                if not b.is_capture(m):
                    self._guardar_matador(m, ply)
                break

        if melhor <= alfa_original:
            tipo = _SUPERIOR
        elif melhor >= beta:
            tipo = _INFERIOR
        else:
            tipo = _EXATO
        self.tt[chave] = (prof, _nota_para_tt(melhor, ply), tipo, melhor_lance)
        return melhor

    def quiescencia(self, b: chess.Board, alfa: int, beta: int, ply: int, qprof: int) -> int:
        """Continua só com capturas (e promoções) até a posição ficar calma.

        Em xeque, todas as respostas legais são examinadas, o que detecta mate nas folhas.
        """
        self._contar_no()

        if b.is_check():
            lances = list(b.legal_moves)
            if not lances:
                return -(MATE - ply)
            if b.halfmove_clock >= 100:
                return 0
            if qprof <= 0:
                return avaliar(b)
            melhor = -INFINITO
        else:
            if b.halfmove_clock >= 100 or _material_insuficiente(b):
                return 0
            if not any(b.generate_legal_moves()):
                return 0  # afogamento: sem isso, o "stand pat" contaria a vantagem inteira
            parado = avaliar(b)  # "stand pat": quem joga pode não capturar nada
            if parado >= beta or qprof <= 0:
                return parado
            alfa = max(alfa, parado)
            melhor = parado
            lances = list(b.generate_legal_captures())
            lances += [
                m
                for m in b.generate_legal_moves(b.pawns, chess.BB_BACKRANKS)
                if m.promotion == chess.QUEEN and not b.is_capture(m)
            ]

        for m in self._ordenar(b, lances, ply, None):
            b.push(m)
            nota = -self.quiescencia(b, -beta, -alfa, ply + 1, qprof - 1)
            b.pop()
            if nota > melhor:
                melhor = nota
            if nota > alfa:
                alfa = nota
            if alfa >= beta:
                break
        return melhor

    def raiz(
        self, b: chess.Board, prof: int, lances: list[chess.Move], margem_cp: int
    ) -> dict[chess.Move, int]:
        """Nota de cada lance da raiz. Lances a até `margem_cp` do melhor ganham nota exata."""
        notas: dict[chess.Move, int] = {}
        melhor = -INFINITO
        for m in lances:
            b.push(m)
            alfa = melhor - margem_cp if melhor > -INFINITO else -INFINITO
            nota = -self.negamax(b, prof - 1, -INFINITO, -alfa, 1)
            b.pop()
            notas[m] = nota
            melhor = max(melhor, nota)
        return notas


def buscar(
    tabuleiro: chess.Board,
    profundidade: int,
    *,
    profundidade_quiescencia: int = 6,
    limite_tempo_s: float | None = None,
    margem_cp: int = 0,
    lances: list[chess.Move] | None = None,
) -> ResultadoBusca:
    """Busca o melhor lance com aprofundamento iterativo de 1 até `profundidade`.

    - `limite_tempo_s`: se dado, para quando o tempo acaba e usa a última profundidade
      concluída (a profundidade 1 sempre termina).
    - `margem_cp`: também calcula a nota exata dos lances a até `margem_cp` do melhor
      (mais lento). Serve para comparar lances quase tão bons, por exemplo ao aplicar ruído.
    - `lances`: restringe os lances considerados na raiz (padrão: todos os legais).
    """
    b = tabuleiro.copy()
    inicio = time.monotonic()
    prazo = inicio + limite_tempo_s if limite_tempo_s else None
    busca = _Busca(profundidade_quiescencia, prazo)

    candidatos = list(lances) if lances is not None else list(b.legal_moves)
    if not candidatos:
        raise ValueError("não há lances legais nesta posição")
    ordem = busca._ordenar(b, candidatos, 0, None)

    notas: dict[chess.Move, int] = {}
    concluida = 0
    for prof in range(1, max(1, profundidade) + 1):
        busca.prazo_ativo = prazo is not None and concluida >= 1
        try:
            novas = busca.raiz(b, prof, ordem, margem_cp)
        except TempoEsgotado:
            b = tabuleiro.copy()  # a busca interrompida deixou lances empilhados
            break
        notas, concluida = novas, prof
        ordem = sorted(ordem, key=lambda m: -notas[m])
        if notas[ordem[0]] >= LIMIAR_MATE:
            break  # já achou mate: aprofundar não muda a escolha
        if prazo is not None and time.monotonic() > prazo:
            break

    melhor = ordem[0]
    return ResultadoBusca(
        melhor=melhor,
        nota=notas[melhor],
        notas=notas,
        profundidade=concluida,
        nos=busca.nos,
        tempo_s=time.monotonic() - inicio,
    )
