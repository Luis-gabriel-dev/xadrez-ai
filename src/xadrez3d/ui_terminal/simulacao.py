"""Simulação para medir se a IA aprende: N partidas da "IA que aprende" contra um
adversário fixo, com análise pelo Stockfish depois de cada uma.

O adversário é o próprio motor num nível fixo, com o sorteio dependendo só da posição.
Ele se comporta como um jogador com manias: na mesma posição, joga sempre o mesmo lance.

Usa um banco separado (padrão `data/simulacao.db`) para não misturar com as suas partidas.

    xadrez-simular --partidas 20 --adversario 3
"""

from __future__ import annotations

import argparse
import random
import sys
import time
import zlib
from pathlib import Path

import chess

from xadrez3d.analysis.avaliador import AvaliadorStockfish
from xadrez3d.config import carregar_config
from xadrez3d.core.partida import Partida
from xadrez3d.engine.motor import escolher_lance
from xadrez3d.memory.banco import Memoria
from xadrez3d.memory.chave import chave_posicao
from xadrez3d.ui_terminal.sessao import Sessao

LIMITE_MEIOS_LANCES = 200


def lance_do_adversario(tabuleiro: chess.Board, nivel: int) -> chess.Move:
    semente = zlib.crc32(chave_posicao(tabuleiro).encode())
    return escolher_lance(tabuleiro, nivel, random.Random(semente))


def jogar_partida(sessao: Sessao, nivel_adversario: int, cor_ia: chess.Color, seed: int):
    forca = sessao.forca(None)
    rng = random.Random(seed)
    adversario = f"Adversário nível {nivel_adversario}"
    p = Partida(
        brancas="IA que aprende" if cor_ia == chess.WHITE else adversario,
        pretas="IA que aprende" if cor_ia == chess.BLACK else adversario,
    )
    while not p.terminou and len(p.lances) < LIMITE_MEIOS_LANCES:
        t = p.tabuleiro
        if p.vez == cor_ia:
            lance = escolher_lance(t, forca.parametros, rng, sessao.memoria_para_motor)
        else:
            lance = lance_do_adversario(t, nivel_adversario)
        p.fazer_lance(lance)
    linhas = sessao.ao_terminar(p, forca, cor_ia)
    return p, forca, linhas


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Mede se a IA que aprende melhora.")
    parser.add_argument("--partidas", type=int, default=20)
    parser.add_argument("--adversario", type=int, default=3, help="nível do adversário fixo")
    parser.add_argument("--profundidade", type=int, default=12, help="profundidade do Stockfish")
    parser.add_argument("--banco", type=Path, help="banco SQLite (padrão: data/simulacao.db)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--limpar", action="store_true", help="apaga o banco antes de começar")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    config = carregar_config()
    banco = args.banco or config.pasta_dados / "simulacao.db"
    if args.limpar and banco.exists():
        banco.unlink()

    with Memoria(banco) as memoria:
        sessao = Sessao(
            config,
            memoria,
            criar_avaliador=lambda: AvaliadorStockfish(config.stockfish.caminho, args.profundidade),
        )
        for i in range(args.partidas):
            cor_ia = chess.WHITE if i % 2 == 0 else chess.BLACK
            inicio = time.monotonic()
            p, forca, linhas = jogar_partida(sessao, args.adversario, cor_ia, args.seed + i)
            fim = p.fim()
            resultado = fim.resultado if fim else "*"
            cor = "brancas" if cor_ia == chess.WHITE else "pretas"
            print(
                f"Partida {i + 1:>2}: IA de {cor:<7} nível {forca.nivel}  {resultado:<7}  "
                f"{len(p.lances):>3} meios-lances  {time.monotonic() - inicio:5.0f}s",
                flush=True,
            )
            for linha in linhas:
                if linha.startswith(("Análise", "Progresso")):
                    print("   ", linha, flush=True)

        print()
        for linha in sessao.linhas_estatisticas(ultimas=args.partidas):
            print(linha)


if __name__ == "__main__":
    main()
