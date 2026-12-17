"""Partidas gravadas: listar, exportar em PGN e abrir a análise no Lichess.

O Lichess recebe só os lances (e a posição inicial, se a partida não começou do
começo): nada de nomes, sem conta e sem criar partida pública. A rota usada é
`lichess.org/analysis/pgn/<lances>`, que abre o tabuleiro de análise.
"""

from __future__ import annotations

import io
from pathlib import Path
from urllib.parse import quote

import chess
import chess.pgn

from xadrez3d.core.aberturas import nome_da_abertura
from xadrez3d.memory.banco import Memoria, PartidaGravada

URL_LICHESS = "https://lichess.org/analysis/pgn/"
LIMITE_LICHESS = 5000
"""O Lichess lê só os primeiros 5000 caracteres do caminho da URL."""


def _jogo(pgn: str) -> chess.pgn.Game:
    jogo = chess.pgn.read_game(io.StringIO(pgn))
    if jogo is None:
        raise ValueError("PGN vazio")
    return jogo


def _lances_sem_sinais(jogo: chess.pgn.Game) -> list[str]:
    """Os lances em SAN com número ("1.", "1...") e sem "+"/"#": o Lichess troca "+" por
    espaço, e calcula xeque e mate sozinho."""
    b = jogo.board()
    partes: list[str] = []
    for i, lance in enumerate(jogo.mainline_moves()):
        san = b.san(lance).rstrip("+#")
        if b.turn == chess.WHITE:
            partes.append(f"{b.fullmove_number}. {san}")
        elif i == 0:
            partes.append(f"{b.fullmove_number}... {san}")
        else:
            partes.append(san)
        b.push(lance)
    return partes


def url_lichess(pgn: str, cor: chess.Color = chess.WHITE) -> tuple[str, bool]:
    """A URL da análise no Lichess, com o tabuleiro do lado de `cor`.

    Devolve (url, completa). `completa` é False se a partida era longa demais para a URL
    e foi cortada (em lances inteiros)."""
    jogo = _jogo(pgn)
    inicio = ""
    if jogo.headers.get("FEN"):
        inicio = f'[FEN "{jogo.headers["FEN"]}"]\n[SetUp "1"]\n\n'
    partes = _lances_sem_sinais(jogo)
    completa = True
    while True:
        caminho = quote(inicio + " ".join(partes), safe="")
        if len(caminho) <= LIMITE_LICHESS or not partes:
            break
        partes.pop()
        completa = False
    orientacao = "white" if cor == chess.WHITE else "black"
    return f"{URL_LICHESS}{caminho}?color={orientacao}", completa


def nome_da_abertura_no_pgn(pgn: str) -> str | None:
    jogo = _jogo(pgn)
    if jogo.headers.get("Opening"):
        return jogo.headers["Opening"]
    return nome_da_abertura(jogo.end().board())


def _resultado_do_jogador(p: PartidaGravada) -> str:
    vitoria = "1-0" if p.cor_ia == chess.BLACK else "0-1"
    if p.resultado == vitoria:
        return "vitória"
    if p.resultado == "1/2-1/2":
        return "empate"
    if p.resultado == "*":
        return "interrompida"
    return "derrota"


def linhas_partidas(memoria: Memoria) -> list[str]:
    """As partidas gravadas, para escolher qual exportar ou abrir no Lichess."""
    partidas = memoria.partidas()
    if not partidas:
        return ["Nenhuma partida gravada ainda."]
    linhas = ["Partidas gravadas (resultado do seu lado):"]
    for p in partidas:
        jogo = _jogo(p.pgn)
        lances = (len(list(jogo.mainline_moves())) + 1) // 2
        texto_lances = f"{lances} lance" + ("s" if lances != 1 else "")
        cor = "brancas" if p.cor_ia == chess.BLACK else "pretas"
        modo = "IA que aprende" if p.modo == "aprende" else "nível fixo"
        abertura = nome_da_abertura_no_pgn(p.pgn) or "abertura fora do livro"
        linhas.append(
            f"  {p.id:>4}  {p.data[:10]}  {_resultado_do_jogador(p):<12} de {cor:<7}  "
            f"nível {p.nivel} ({modo}), {texto_lances}, {abertura}"
        )
    linhas.append("Exportar: --exportar ARQUIVO.pgn [--partida N]. Lichess: --lichess [N].")
    return linhas


def exportar(memoria: Memoria, destino: Path, partida_id: int | None = None) -> int:
    """Grava num arquivo PGN uma partida (`partida_id`) ou todas. Devolve quantas."""
    if partida_id is None:
        partidas = memoria.partidas()
    else:
        achada = memoria.partida(partida_id)
        if achada is None:
            raise ValueError(f"a partida {partida_id} não existe")
        partidas = [achada]
    if not partidas:
        raise ValueError("não há partidas gravadas")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n\n".join(p.pgn.strip() for p in partidas) + "\n", encoding="utf-8")
    return len(partidas)


def url_da_partida(memoria: Memoria, partida_id: int | None = None) -> tuple[str, bool]:
    """A URL do Lichess para a partida `partida_id` (ou a última), do lado do jogador."""
    if partida_id is None:
        todas = memoria.partidas()
        if not todas:
            raise ValueError("não há partidas gravadas")
        p = todas[-1]
    else:
        achada = memoria.partida(partida_id)
        if achada is None:
            raise ValueError(f"a partida {partida_id} não existe")
        p = achada
    return url_lichess(p.pgn, not p.cor_ia)
