"""Interpreta o que o jogador digita: um lance (SAN ou UCI) ou um comando."""

from __future__ import annotations

import re
from dataclasses import dataclass

import chess

COMANDOS = {
    "desfazer": "volta o seu último lance (e a resposta da IA)",
    "lances": "lista os lances legais",
    "ajuda": "mostra esta ajuda",
    "sair": "encerra a partida (ela é salva mesmo assim)",
}

_UCI = re.compile(r"^[a-h][1-8][a-h][1-8][qrbn]?$")


class EntradaInvalida(ValueError):
    """O texto não é um comando nem um lance legal. A mensagem explica o motivo."""


@dataclass(frozen=True)
class Comando:
    nome: str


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
    """Formas toleradas: 'o-o' -> 'O-O', 'nf3' -> 'Nf3', 'e8' -> 'e8=Q'."""
    variantes = [texto]
    if texto.lower() in ("o-o", "o-o-o"):
        variantes.append(texto.upper())
    if texto[:1] in "nrqkb":
        # 'b' sozinho pode ser peão da coluna b ('bxc3'); por isso a forma original vem antes.
        variantes.append(texto[0].upper() + texto[1:])
    if re.fullmatch(r"[a-h](x[a-h])?[18]\+?#?", texto):
        variantes.append(texto.rstrip("+#") + "=Q")
    return variantes


def interpretar(tabuleiro: chess.Board, texto: str) -> chess.Move | Comando:
    """Converte o texto em `chess.Move` legal ou `Comando`. Levanta `EntradaInvalida`."""
    texto = texto.strip()
    if not texto:
        raise EntradaInvalida("Digite um lance (ex.: e4, Nf3 ou g1f3) ou 'ajuda'.")
    if texto.lower() in COMANDOS:
        return Comando(texto.lower())

    if _UCI.match(texto.lower()):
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
