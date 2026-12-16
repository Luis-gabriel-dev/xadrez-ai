"""Ponto de entrada do motor: `escolher_lance`.

É a única função que decide os lances da IA. A força vem só dos parâmetros
(`ParametrosForca`). O ruído e a aleatoriedade usam um `random.Random` injetável,
para os testes serem reproduzíveis.

Com uma memória de erros, antes de buscar o motor consulta os erros já cometidos
naquela posição: erro grave conhecido é descartado (a menos que não sobre nada) e
os outros erros recebem uma penalidade igual à perda medida pelo Stockfish.

Ordem: mate em 1, memória, livro de aberturas, lance aleatório (níveis baixos), busca.
"""

from __future__ import annotations

import logging
import math
import random
from typing import Protocol

import chess

from xadrez3d.core.aberturas import Livro, livro_padrao
from xadrez3d.engine.busca import buscar
from xadrez3d.engine.niveis import ParametrosForca, parametros_do_nivel
from xadrez3d.memory.banco import ErroMemorizado
from xadrez3d.memory.chave import chave_posicao

log = logging.getLogger(__name__)


class FonteDeErros(Protocol):
    """O que o motor precisa da memória (a classe `Memoria` atende)."""

    def erros_na_posicao(self, chave: str) -> list[ErroMemorizado]: ...


def _mate_em_1(b: chess.Board, lances: list[chess.Move]) -> chess.Move | None:
    for m in lances:
        b.push(m)
        mate = b.is_checkmate()
        b.pop()
        if mate:
            return m
    return None


def filtrar_pela_memoria(
    tabuleiro: chess.Board, lances: list[chess.Move], memoria: FonteDeErros
) -> tuple[list[chess.Move], dict[chess.Move, int]]:
    """Devolve (lances permitidos, penalidade em centipeões por lance)."""
    erros = memoria.erros_na_posicao(chave_posicao(tabuleiro))
    if not erros:
        return lances, {}

    graves = {e.lance for e in erros if e.grave}
    permitidos = [m for m in lances if m not in graves]
    if not permitidos:
        log.info("todos os lances são erros graves conhecidos; nenhum foi descartado")
        permitidos = lances
    else:
        for m in graves & set(lances):
            log.info("descartado %s: erro grave já cometido nesta posição", m.uci())

    penalidades = {e.lance: e.perda_cp for e in erros if e.lance in permitidos and e.perda_cp > 0}
    for m, p in penalidades.items():
        log.info("penalidade de %d cp em %s: erro já cometido nesta posição", p, m.uci())
    return permitidos, penalidades


def lance_do_livro(
    tabuleiro: chess.Board,
    livro: Livro,
    rng: random.Random,
    permitidos: list[chess.Move],
    penalidades: dict[chess.Move, int],
) -> chess.Move | None:
    """Sorteia um lance do livro de aberturas, ou None se a posição não está nele.

    Só entram lances que a memória permite e sem erro registrado. O peso de cada lance é
    a raiz de quantas linhas passam por ele: as linhas mais comuns saem mais, sem
    abafar as outras."""
    candidatos = {
        m: n for m, n in livro.lances(tabuleiro).items() if m in permitidos and m not in penalidades
    }
    if not candidatos:
        return None
    ordem = sorted(candidatos, key=lambda m: m.uci())  # sorteio reproduzível com a seed
    lance = rng.choices(ordem, weights=[math.sqrt(candidatos[m]) for m in ordem])[0]
    log.debug("livro: %s", lance.uci())
    return lance


def escolher_lance(
    tabuleiro: chess.Board,
    nivel: int | ParametrosForca,
    rng: random.Random | None = None,
    memoria: FonteDeErros | None = None,
    livro: Livro | None = None,
) -> chess.Move:
    """Escolhe o lance da IA para quem tem a vez em `tabuleiro`. Não altera o tabuleiro.

    `nivel` é um número de 1 a 5 ou um `ParametrosForca` personalizado.
    `memoria`, se dada, faz o motor evitar erros que já cometeu nesta posição.
    Nos primeiros `lances_livro` meios-lances da partida, se a posição está no livro de
    aberturas (`livro`, ou o do projeto), o lance sai dele.
    """
    params = nivel if isinstance(nivel, ParametrosForca) else parametros_do_nivel(nivel)
    rng = rng or random.Random()
    b = tabuleiro.copy()

    lances = list(b.legal_moves)
    if not lances:
        raise ValueError("não há lances legais nesta posição")
    if len(lances) == 1:
        return lances[0]

    # Em qualquer nível, a IA nunca deixa passar um mate em 1.
    mate = _mate_em_1(b, lances)
    if mate is not None:
        log.debug("mate em 1: %s", mate.uci())
        return mate

    penalidades: dict[chess.Move, int] = {}
    if memoria is not None:
        lances, penalidades = filtrar_pela_memoria(b, lances, memoria)
        if len(lances) == 1:
            return lances[0]

    if b.ply() < params.lances_livro:
        do_livro = lance_do_livro(b, livro or livro_padrao(), rng, lances, penalidades)
        if do_livro is not None:
            return do_livro

    # O lance aleatório também respeita a memória: não sorteia um erro grave conhecido.
    if params.chance_aleatorio > 0 and rng.random() < params.chance_aleatorio:
        lance = rng.choice(lances)
        log.debug("lance aleatório: %s", lance.uci())
        return lance

    # Lances a até 3 desvios do ruído, ou até a maior penalidade, precisam de nota exata
    # para a comparação final ser justa.
    margem = max(int(3 * params.ruido_cp), max(penalidades.values(), default=0))
    resultado = buscar(
        b,
        params.profundidade,
        profundidade_quiescencia=params.profundidade_quiescencia,
        limite_tempo_s=params.limite_tempo_s,
        margem_cp=margem,
        lances=lances,
    )
    log.debug(
        "busca: melhor=%s nota=%d prof=%d nós=%d tempo=%.2fs",
        resultado.melhor.uci(),
        resultado.nota,
        resultado.profundidade,
        resultado.nos,
        resultado.tempo_s,
    )

    if params.ruido_cp <= 0 and not penalidades:
        return resultado.melhor

    # Só os lances dentro da margem têm nota exata; os outros têm apenas um limite superior
    # (podem ser muito piores) e por isso ficam fora do sorteio. Como a margem cobre a maior
    # penalidade, nenhum deles poderia vencer o melhor lance mesmo com nota exata.
    piso = resultado.nota - margem
    notas = {
        m: n - penalidades.get(m, 0) + (rng.gauss(0, params.ruido_cp) if params.ruido_cp else 0)
        for m, n in resultado.notas.items()
        if n >= piso
    }
    lance = max(notas, key=notas.__getitem__)
    if lance != resultado.melhor:
        log.debug(
            "escolhido %s (sem ruído/penalidade seria %s)", lance.uci(), resultado.melhor.uci()
        )
    return lance
