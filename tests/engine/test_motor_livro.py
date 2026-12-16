"""O motor e o livro de aberturas: o livro dá variedade no começo, mas não passa por
cima do mate em 1 nem da memória de erros."""

import random
from dataclasses import replace

import chess

from xadrez3d.core.aberturas import Livro, ler_linhas, livro_padrao
from xadrez3d.engine.motor import escolher_lance
from xadrez3d.engine.niveis import NIVEIS, ParametrosForca
from xadrez3d.memory.banco import ErroMemorizado

SO_ITALIANA = Livro(ler_linhas("Italiana\te4 e5 Nf3 Nc6 Bc4 Bc5\n"))


class MemoriaFalsa:
    def __init__(self, erros: list[ErroMemorizado]) -> None:
        self.erros = erros

    def erros_na_posicao(self, chave: str) -> list[ErroMemorizado]:
        return self.erros


def _erro(uci: str, categoria: str = "erro_grave") -> ErroMemorizado:
    return ErroMemorizado(chess.Move.from_uci(uci), None, 400, categoria, "posicional", 1)


def test_lance_do_comeco_sai_do_livro():
    params = ParametrosForca(profundidade=1, lances_livro=10)
    for seed in range(20):
        b = chess.Board()
        lance = escolher_lance(b, params, random.Random(seed))
        assert lance in livro_padrao().lances(b)


def test_livro_varia_com_a_seed_e_repete_com_a_mesma():
    params = replace(NIVEIS[4], lances_livro=10)
    b = chess.Board()
    lances = {escolher_lance(b, params, random.Random(s)) for s in range(40)}
    assert len(lances) >= 3
    assert escolher_lance(b, params, random.Random(5)) == escolher_lance(
        b, params, random.Random(5)
    )


def test_segue_a_linha_do_livro_dado():
    params = ParametrosForca(profundidade=1, lances_livro=10)
    b = chess.Board()
    for esperado in "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5".split():
        lance = escolher_lance(b, params, random.Random(0), livro=SO_ITALIANA)
        assert lance.uci() == esperado
        b.push(lance)


def test_sem_lances_livro_o_livro_nao_e_usado():
    # Profundidade 1 sem livro nunca joga 1.b3 (a busca prefere lances centrais); com um
    # livro que só tem 1.b3, joga.
    so_b3 = Livro(ler_linhas("Larsen\tb3\n"))
    com = ParametrosForca(profundidade=1, lances_livro=4)
    sem = ParametrosForca(profundidade=1, lances_livro=0)
    assert escolher_lance(chess.Board(), com, random.Random(0), livro=so_b3).uci() == "b2b3"
    assert escolher_lance(chess.Board(), sem, random.Random(0), livro=so_b3).uci() != "b2b3"


def test_depois_do_limite_de_meios_lances_o_livro_para():
    params = ParametrosForca(profundidade=1, lances_livro=2)
    b = chess.Board()
    b.push_san("e4")
    b.push_san("e5")  # ply 2: já passou do limite
    so_nf3 = Livro(ler_linhas("X\te4 e5 a3\n"))
    assert escolher_lance(b, params, random.Random(0), livro=so_nf3).uci() != "a2a3"


def test_erro_grave_na_memoria_tira_o_lance_do_livro():
    params = ParametrosForca(profundidade=1, lances_livro=10)
    memoria = MemoriaFalsa([_erro("e2e4")])
    for seed in range(20):
        lance = escolher_lance(chess.Board(), params, random.Random(seed), memoria)
        assert lance.uci() != "e2e4"


def test_erro_leve_na_memoria_tambem_tira_o_lance_do_livro():
    params = ParametrosForca(profundidade=1, lances_livro=10)
    memoria = MemoriaFalsa([_erro("e2e4", "imprecisao")])
    so_e4 = Livro(ler_linhas("X\te4\n"))
    lance = escolher_lance(chess.Board(), params, random.Random(0), memoria, livro=so_e4)
    assert lance.uci() != "e2e4"  # o livro fica sem candidatos e a busca decide


def test_mate_em_1_vem_antes_do_livro():
    # Mate do pastor: na posição do livro abaixo, o livro mandaria a3, mas há mate.
    sans = "e4 e5 Bc4 Nc6 Qh5 Nf6"
    livro = Livro(ler_linhas(f"Pastor\t{sans} a3\n"))
    b = chess.Board()
    for san in sans.split():
        b.push_san(san)
    params = ParametrosForca(profundidade=1, lances_livro=20)
    assert escolher_lance(b, params, random.Random(0), livro=livro).uci() == "h5f7"


def test_niveis_usam_mais_livro_quanto_mais_fortes():
    usos = [NIVEIS[n].lances_livro for n in sorted(NIVEIS)]
    assert usos == sorted(usos) and usos[0] > 0
