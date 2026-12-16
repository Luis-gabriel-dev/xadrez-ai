"""Livro de aberturas: uma lista própria, em português, de aberturas e suas linhas.

Aqui só ficam os dados e duas perguntas sobre eles: que lances do livro saem de uma
posição, e qual o nome da abertura de uma partida. Quem decide jogar um lance do livro
é o motor (`engine/motor.py`).

As posições são indexadas pelo hash Zobrist do python-chess (o mesmo dos livros
Polyglot), então duas ordens de lances que chegam na mesma posição contam igual.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import chess
import chess.polyglot

ARQUIVO_PADRAO = Path(__file__).parent / "dados" / "aberturas.tsv"


@dataclass(frozen=True)
class Linha:
    nome: str
    lances: tuple[chess.Move, ...]


def _chave(b: chess.Board) -> int:
    return chess.polyglot.zobrist_hash(b)


def ler_linhas(texto: str) -> list[Linha]:
    """Lê o formato `nome<TAB>lances em SAN`. Linhas vazias e com `#` são ignoradas.

    Levanta `ValueError` (com o número da linha) se algum lance não for legal."""
    linhas = []
    for numero, bruta in enumerate(texto.splitlines(), start=1):
        bruta = bruta.strip()
        if not bruta or bruta.startswith("#"):
            continue
        nome, sep, sans = bruta.partition("\t")
        if not sep or not nome.strip() or not sans.split():
            raise ValueError(f"linha {numero}: esperado 'nome<TAB>lances'")
        b = chess.Board()
        lances = []
        for san in sans.split():
            try:
                lance = b.parse_san(san)
            except ValueError as e:
                raise ValueError(f"linha {numero} ({nome.strip()}): lance inválido {san}") from e
            b.push(lance)
            lances.append(lance)
        linhas.append(Linha(nome.strip(), tuple(lances)))
    return linhas


class Livro:
    def __init__(self, linhas: list[Linha]) -> None:
        self.linhas = linhas
        self._continuacoes: dict[int, Counter[chess.Move]] = {}
        self._nomes: dict[int, str] = {}
        for linha in linhas:
            b = chess.Board()
            for lance in linha.lances:
                self._continuacoes.setdefault(_chave(b), Counter())[lance] += 1
                b.push(lance)
            # Se duas linhas dão nomes à mesma posição, vale a primeira do arquivo.
            self._nomes.setdefault(_chave(b), linha.nome)

    def __len__(self) -> int:
        return len(self.linhas)

    def lances(self, tabuleiro: chess.Board) -> dict[chess.Move, int]:
        """Lances do livro nesta posição, com o peso de cada um (quantas linhas passam por
        ele). Vazio se a posição não está no livro."""
        contagem = self._continuacoes.get(_chave(tabuleiro))
        if not contagem:
            return {}
        return {m: n for m, n in contagem.items() if tabuleiro.is_legal(m)}

    def nome_da_posicao(self, tabuleiro: chess.Board) -> str | None:
        """O nome desta posição exata, se o livro der nome a ela."""
        return self._nomes.get(_chave(tabuleiro))

    def nome(self, tabuleiro: chess.Board) -> str | None:
        """O nome da abertura da partida: o da posição mais funda, desde o começo, que o
        livro conhece. Depois de sair do livro, o nome continua o último achado."""
        b = tabuleiro.root()
        achado = self.nome_da_posicao(b)
        for lance in tabuleiro.move_stack:
            b.push(lance)
            achado = self.nome_da_posicao(b) or achado
        return achado


def carregar_livro(caminho: Path = ARQUIVO_PADRAO) -> Livro:
    return Livro(ler_linhas(caminho.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def livro_padrao() -> Livro:
    """O livro do projeto, lido uma vez só."""
    return carregar_livro()


def nome_da_abertura(tabuleiro: chess.Board) -> str | None:
    """Atalho: o nome da abertura da partida pelo livro do projeto."""
    return livro_padrao().nome(tabuleiro)
