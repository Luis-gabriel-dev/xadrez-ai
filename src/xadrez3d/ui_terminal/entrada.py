"""Interpreta o que o jogador digita: um lance (SAN ou UCI) ou um comando."""

from __future__ import annotations

import re
from dataclasses import dataclass

import chess

COMANDOS = {
    "desfazer": "volta o seu último lance (e a resposta da IA)",
    "lances": "lista os lances legais",
    "dica": "modo iniciante: uma dica (repita para uma dica maior, até o lance exato)",
    "explicar": "modo iniciante: explica o último lance da IA",
    "glossario": "explica uma jogada ou tática (ex.: glossario roque); sozinho, lista os termos",
    "estatisticas": "erros graves da IA por partida e o nível da IA que aprende",
    "ajuda": "mostra esta ajuda",
    "sair": "encerra a partida (ela é salva mesmo assim)",
}

_APELIDOS = {
    "estatísticas": "estatisticas",
    "stats": "estatisticas",
    "glossário": "glossario",
    "dicas": "dica",
}

_UCI = re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")


class EntradaInvalida(ValueError):
    """O texto não é um comando nem um lance legal. A mensagem explica o motivo."""


@dataclass(frozen=True)
class Comando:
    nome: str
    argumento: str = ""
    """O resto do texto (ex.: o termo em 'glossario roque')."""


_CASA = re.compile(r"^[a-h][1-8]$")


def casa_digitada(texto: str) -> chess.Square | None:
    """A casa, se o texto for só uma casa ('e2', 'G1'); senão None."""
    texto = texto.strip().lower()
    return chess.parse_square(texto) if _CASA.match(texto) else None


def _tentar_san(tabuleiro: chess.Board, texto: str) -> chess.Move | None:
    try:
        return tabuleiro.parse_san(texto)
    except chess.AmbiguousMoveError as e:
        raise EntradaInvalida(
            f"'{texto}' é ambíguo: mais de uma peça pode ir para lá. "
            "Diga de onde ela sai, como Nbd2, ou use UCI, como b1d2."
        ) from e
    except ValueError:  # InvalidMoveError e IllegalMoveError
        return None


def _variantes_san(texto: str) -> list[str]:
    """Formas toleradas: 'o-o' -> 'O-O', 'e8' -> 'e8=Q', 'nf3' -> 'Nf3'.

    A ordem importa: minúscula é peão primeiro. 'bxc8' é o peão promovendo (bxc8=Q)
    antes de ser o bispo capturando (Bxc8); 'bxc3' é o peão antes do bispo.
    """
    variantes = [texto]
    if texto.lower() in ("o-o", "o-o-o"):
        variantes.append(texto.upper())
    if re.fullmatch(r"[a-h](x[a-h])?[18]\+?#?", texto):
        variantes.append(texto.rstrip("+#") + "=Q")
    if texto[:1] in "nrqkb":
        variantes.append(texto[0].upper() + texto[1:])
    return variantes


def interpretar(tabuleiro: chess.Board, texto: str) -> chess.Move | Comando:
    """Converte o texto em `chess.Move` legal ou `Comando`. Levanta `EntradaInvalida`."""
    texto = texto.strip()
    if not texto:
        raise EntradaInvalida("Digite um lance (ex.: e4, Nf3 ou g1f3) ou 'ajuda'.")
    primeira, _, resto = texto.partition(" ")
    comando = _APELIDOS.get(primeira.lower(), primeira.lower())
    if comando in COMANDOS and (not resto.strip() or comando == "glossario"):
        return Comando(comando, resto.strip())

    # Maiúscula de peça no início é SAN ("B1c3" é o bispo de b1, não a casa b1).
    if texto[0] not in "NBRQK" and _UCI.match(texto.lower()):
        try:
            lance = chess.Move.from_uci(texto.lower())
        except ValueError as e:  # por exemplo, a1a1 (origem = destino)
            raise EntradaInvalida(f"{texto} não é um lance: a peça precisa sair da casa.") from e
        if lance in tabuleiro.legal_moves:
            return lance
        # Promoção sem dizer a peça: vira dama.
        com_dama = chess.Move(lance.from_square, lance.to_square, chess.QUEEN)
        if lance.promotion is None and com_dama in tabuleiro.legal_moves:
            return com_dama
        raise EntradaInvalida(
            f"{texto} não é um lance legal agora. Digite 'lances' para ver as opções."
        )

    for variante in _variantes_san(texto):
        lance = _tentar_san(tabuleiro, variante)
        if lance is not None:
            return lance

    raise EntradaInvalida(
        f"Não entendi '{texto}' como lance legal. Use SAN (e4, Nf3, O-O, exd5, e8=Q) "
        "ou UCI (e2e4, g1f3). Digite 'lances' para ver as opções."
    )
